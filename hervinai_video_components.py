"""
GetVideoComponentHervinai —— 视频拆分成 VIDEO + IMAGE（空输入安全）
==================================================================

本文件是**独立新增**的第五个节点，不改动、不继承、不覆盖任何已有节点
（``LoadImageHervinai`` / ``LoadAudioHervinai`` / ``LoadVideoHervinai`` /
``BatchImagesEmptyHervinai``）。删掉本目录仍然等于完全卸载。

功能
----
输入一个 ``VIDEO``，输出四路：

=====================  ======  ==========================================
端口                   类型    说明
=====================  ======  ==========================================
``video``              VIDEO   原始视频对象，**原样透传**（保留音轨与预览）
``images``             IMAGE   按配置抽出的帧，**单个批次** ``[N,H,W,C]``
``audio``              AUDIO   抽取窗口内的音轨（视频没音轨时是 ``None``）
``fps``                FLOAT   抽出的帧的**内容帧率**，供下游保持原速
=====================  ======  ==========================================

核心的官方节点 ``GetVideoComponents`` 只能一次性解出**全部**帧
（10 秒 30fps 的 1080p 视频 = 300 帧 × 24MB ≈ 7.4 GB），
既没有帧数上限，也没有帧率控制、也没有隔帧取。
本节点补上这三个控制。

三个配置参数
------------
=====================  ======  ==========================================
参数                   默认    含义
=====================  ======  ==========================================
``max_frames``         30      最多抽多少帧。``0`` = 不限
``fps``                24      目标帧率。``0`` = 保持源帧率；其它值 = 重采样
``select_every_nth``   1       隔几帧取一帧。``1`` = 全取
=====================  ======  ==========================================

处理顺序与 VHS / 本包 ``LoadVideoHervinai`` 完全一致::

    重采样帧率 → 隔帧取 → 帧数封顶

帧率重采样放在隔帧取**之前**（VHS 的 ``fps=`` 滤镜就在
``select_every_nth`` 之前），两者的顺序换了结果就不一样。

**最终每秒多少帧** = ``fps / select_every_nth``。
例如 ``fps=24``、``select_every_nth=2`` → 内容帧率 12，
即每秒 12 帧。``fps`` 输出口给的就是这个值——
把它接到下游 ``CreateVideo`` 的 fps 上，重建的视频速度和原片一致。

取帧路径
--------
与核心 ``GetVideoComponents`` 走**同一条**路径
（``video.get_components().images``），所以像素格式、旋转角
（rotation metadata）、10bit / HDR 的处理与核心一致，
不会出现"颜色对不上"或"方向歪了"。

但核心那条路径会解出**全部**帧。这里先用 ``as_trimmed()`` 把时间窗口
裁短，只解出需要的部分——连续窗口对视频编码最友好（顺序解码），
比逐帧随机 seek 快得多。

视频那一路为什么是**原样透传**而不是按配置重建
------------------------------------------------
重建视频要重新编码，会**丢掉原始音轨**，画布预览也得重新编码才出得来
（编码失败预览就没了）。代价远大于收益。
所以帧处理参数只作用于 ``images`` / ``audio`` 两路，
``video`` 保持原视频对象不变——这与本包 ``LoadVideoHervinai``
已经确立的策略一致（见 topics/06）。

需要"VIDEO 与 IMAGE 逐帧完全一致"时，用核心的
``Get Video Components`` 节点拆 VIDEO。

空输入 / 空输出
---------------
``video`` 没连、或者连过来的上游输出是 ``None`` 时，
``video`` / ``images`` / ``audio`` / ``fps`` **全部输出 None**，不报错。
这正是本包存在的意义：没有素材的支路直接断开，而不是中断整条流水线。

抽帧失败（视频损坏等）时也是降级而不是崩溃：
``images`` 输出 ``None``，``video`` 仍然原样透传。

实现风格
--------
V1 写法（``INPUT_TYPES`` + 实例方法 ``run``），**不继承核心类**：

- 本节点没有文件选择器，没有可继承的核心基类；
- 不继承核心 V3 类就完全绕开了 classproperty 缓存继承陷阱
  （见 topics/03，症状是 ``list index out of range``）。

抽帧流水线的复用是**惰性导入**的：``_extract_video_components`` 在
``hervinai_none_nodes`` 里，那个模块顶层要 import ``folder_paths``。
放在函数里导入，一是本文件能被离线测试直接加载，
二是万一那个模块不可用，本节点还能走退化路径（直接
``video.get_components()``）而不是整个挂掉。
"""

import logging

logger = logging.getLogger("hervinai-none")
LOG_TAG = "[hervinai-none]"

# 默认值（与用户约定的接口一致）
_DEFAULT_MAX_FRAMES = 30
_DEFAULT_FPS = 24.0
_DEFAULT_SELECT_EVERY_NTH = 1

# 测试注入口：离线测试可以往这里塞一个抽帧函数，签名与
# ``_extract_video_components`` 一致：
#     (video, max_frames, skip_first_frames, select_every_nth, force_rate)
#     -> (images, audio)
# 生产环境保持 None，走正常路径。
VIDEO_EXTRACTOR = None


def _safe_int(value, default: int) -> int:
    """把用户填的值转成 int；转不了就用默认值。"""
    try:
        if value is None:
            return default
        return int(value)
    except Exception:
        return default


def _safe_float(value, default: float) -> float:
    """把用户填的值转成 float；转不了就用默认值。"""
    try:
        if value is None:
            return default
        return float(value)
    except Exception:
        return default


def _is_empty_tensor(value) -> bool:
    """IMAGE 张量是否视为空。

    ``None`` 是空；核心解出一帧都没有时给的是 ``torch.zeros(0,0,0,3)``
    这样的 0 帧张量，也算空。不 import torch——只做鸭子类型判断。
    """
    if value is None:
        return True
    shape = getattr(value, "shape", None)
    if shape is None:
        return False
    try:
        return len(shape) == 0 or shape[0] == 0
    except Exception:
        return False


def _source_fps(video) -> float:
    """读源视频的帧率。读不到返回 0.0。

    ``get_frame_rate()`` 是纯元数据查询，不解码画面，很便宜。
    """
    if video is None:
        return 0.0
    try:
        rate = video.get_frame_rate()
        return float(rate) if rate else 0.0
    except Exception:
        return 0.0


def _import_extractor():
    """拿到本包的抽帧流水线 ``_extract_video_components``。

    两种导入方式都试：

    - ``from .hervinai_none_nodes import ...``——正常情况（作为包的一部分加载）。
    - ``from hervinai_none_nodes import ...``——被当作独立模块加载时
      （离线测试就是这种），相对导入没有 parent package 会抛
      ``attempted relative import with no known parent package``。

    两个都失败返回 ``None``，调用方走退化路径。
    """
    try:
        from .hervinai_none_nodes import _extract_video_components
        return _extract_video_components
    except Exception:
        pass

    try:
        from hervinai_none_nodes import _extract_video_components
        return _extract_video_components
    except Exception as exc:
        logger.warning(
            "%s GetVideoComponentHervinai 无法复用抽帧流水线，"
            "退回核心 get_components：%s", LOG_TAG, exc,
        )
        return None


def _degraded_extract(video, max_frames: int, select_every_nth: int, fps: float):
    """退化抽帧路径：直接 ``video.get_components()``。

    正常路径（``_extract_video_components``）会先用 ``as_trimmed()``
    裁解码窗口，只解需要的帧；退化路径解出**全部**帧再自己处理，
    长视频会占很多内存。所以退化路径只作为"抽帧模块不可用"时的兜底。

    返回 ``(images, audio)``。
    """
    try:
        components = video.get_components()
        images = getattr(components, "images", None)
        audio = getattr(components, "audio", None)
    except Exception as exc:
        logger.warning(
            "%s GetVideoComponentHervinai 抽帧失败，按空处理：%s", LOG_TAG, exc,
        )
        return (None, None)

    if images is None:
        return (None, audio)

    # 帧率重采样：按时间戳就近挑帧（与正常路径同一套逻辑）。
    src_fps = _source_fps(video)
    if fps > 0 and src_fps > 0 and abs(fps - src_fps) > 1e-6:
        try:
            n = int(images.shape[0])
            if n > 0:
                out_n = max(1, int(round((n / src_fps) * fps)))
                idx = []
                for i in range(out_n):
                    j = int(round((i / fps) * src_fps))
                    idx.append(max(0, min(n - 1, j)))
                images = images[idx]
        except Exception as exc:
            logger.warning(
                "%s GetVideoComponentHervinai 帧率重采样失败，用原帧率：%s",
                LOG_TAG, exc,
            )

    # 隔帧取
    if select_every_nth > 1:
        try:
            images = images[::select_every_nth]
        except Exception:
            pass

    # 帧数封顶
    if max_frames > 0:
        try:
            if images.shape[0] > max_frames:
                images = images[:max_frames]
        except Exception:
            pass

    if _is_empty_tensor(images):
        images = None

    return (images, audio)


class GetVideoComponentHervinai:
    """视频拆分：VIDEO 进，VIDEO + IMAGE 出，空输入不出错。"""

    @classmethod
    def INPUT_TYPES(cls):
        # video 放在 optional：没连任何视频也是合法状态（输出全 None），
        # 本包整个存在意义就是"空输入不报错"。
        return {
            "required": {
                "max_frames": ("INT", {
                    "default": _DEFAULT_MAX_FRAMES,
                    "min": 0,
                    "max": 1000000,
                    "step": 1,
                    "display": "number",
                }),
                "fps": ("FLOAT", {
                    "default": _DEFAULT_FPS,
                    "min": 0.0,
                    "max": 1000.0,
                    "step": 0.1,
                    "display": "number",
                }),
                "select_every_nth": ("INT", {
                    "default": _DEFAULT_SELECT_EVERY_NTH,
                    "min": 1,
                    "max": 1000000,
                    "step": 1,
                    "display": "number",
                }),
            },
            "optional": {
                "video": ("VIDEO",),
            },
        }

    RETURN_TYPES = (
        "VIDEO",   # video             原视频对象透传
        "IMAGE",   # images            单一批次 [N,H,W,C]
        "AUDIO",   # audio             抽取窗口内的音轨
        "FLOAT",   # fps               内容帧率 = fps / select_every_nth
    )
    RETURN_NAMES = (
        "video",
        "images",
        "audio",
        "fps",
    )
    # 全部单值输出，绝不用列表输出。
    # images 是**单个批次张量**（下游一次收全部帧），
    # 列表输出会让下游按项逐帧执行——那是本包 v1.0.4 刚修掉的问题。
    # AUDIO 是字典、VIDEO 是对象，也没法走列表输出。
    OUTPUT_IS_LIST = (False,) * len(RETURN_TYPES)

    FUNCTION = "run"
    CATEGORY = "hervinai-none"
    DESCRIPTION = (
        "视频拆分：VIDEO 进，VIDEO + IMAGE + AUDIO + FPS 出。"
        "按 max_frames（最多多少帧，默认 30）、fps（目标帧率，默认 24）、"
        "select_every_nth（隔几帧取一帧，默认 1）配置抽帧；"
        "images 是单个批次，下游一次收全部帧；"
        "video 原样透传保留音轨与预览；空输入全部输出 None。"
    )

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        # 什么都不校验：空输入本来就是本节点的合法状态。
        return True

    @staticmethod
    def _extract(video, max_frames: int, select_every_nth: int, fps: float):
        """抽帧 + 取音轨。返回 ``(images, audio)``。

        优先复用本包 ``LoadVideoHervinai`` 的那条抽帧流水线
        （``_extract_video_components``）：它已经处理好了
        "跳过开头 → 重采样帧率 → 隔帧取 → 帧数封顶"的顺序，
        并且会用 ``as_trimmed()`` 裁解码窗口，
        让核心解码器**只解需要的帧**而不是解完再丢。
        """
        extractor = VIDEO_EXTRACTOR
        if extractor is None:
            extractor = _import_extractor()

        if extractor is not None:
            try:
                images, audio = extractor(
                    video,
                    max_frames,
                    skip_first_frames=0,
                    select_every_nth=select_every_nth,
                    force_rate=fps,
                )
                if _is_empty_tensor(images):
                    images = None
                return (images, audio)
            except Exception as exc:
                logger.warning(
                    "%s GetVideoComponentHervinai 抽帧流水线失败，"
                    "退回核心 get_components：%s", LOG_TAG, exc,
                )

        return _degraded_extract(video, max_frames, select_every_nth, fps)

    def run(self, video=None,
            max_frames=_DEFAULT_MAX_FRAMES,
            fps=_DEFAULT_FPS,
            select_every_nth=_DEFAULT_SELECT_EVERY_NTH):
        # ---- 参数归一化（用户可能填了奇怪的值）----
        max_frames = _safe_int(max_frames, _DEFAULT_MAX_FRAMES)
        if max_frames < 0:
            max_frames = 0

        fps = _safe_float(fps, _DEFAULT_FPS)
        if fps < 0:
            fps = 0.0

        select_every_nth = _safe_int(select_every_nth, _DEFAULT_SELECT_EVERY_NTH)
        if select_every_nth < 1:
            select_every_nth = 1

        # ---- 空输入：全部输出 None，不报错 ----
        if video is None:
            return (None, None, None, None)

        # ---- 抽帧 + 音轨 ----
        images, audio = self._extract(video, max_frames, select_every_nth, fps)

        # ---- 内容帧率 ----
        #
        # 真正重采样到目标帧率的前提是"源帧率已知"（源帧率未知时
        # 抽帧流水线不会重采样，帧还是源帧率）。所以这里要用
        # 同一个判据，不能只看用户填的 fps。
        src_fps = _source_fps(video)
        resampled = fps > 0 and src_fps > 0
        base_rate = fps if resampled else src_fps
        out_fps = (base_rate / select_every_nth) if base_rate > 0 else None

        # ⚠ 返回顺序必须与 RETURN_TYPES / RETURN_NAMES **严格一致**：
        #   0 video  1 images  2 audio  3 fps
        # 前端按槽位下标取返回值，顺序错了会张冠李戴。
        return (
            video,     # video  原视频对象原样透传
            images,    # images 单一批次
            audio,     # audio  抽取窗口内的音轨
            out_fps,   # fps    内容帧率
        )


NODE_CLASS_MAPPINGS = {
    "GetVideoComponentHervinai": GetVideoComponentHervinai,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GetVideoComponentHervinai": "Get Video Component Hervinai 空输入安全视频拆分",
}

logger.info(
    "%s GetVideoComponentHervinai 已注册（V1，VIDEO 进 VIDEO+IMAGE+AUDIO+FPS 出，"
    "max_frames=%d / fps=%s / select_every_nth=%d，全空输出 None）",
    LOG_TAG, _DEFAULT_MAX_FRAMES, _DEFAULT_FPS, _DEFAULT_SELECT_EVERY_NTH,
)
