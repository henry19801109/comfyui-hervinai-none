"""
GetVideoComponentHervinai —— 视频拆分成 VIDEO + IMAGE（空输入安全）
==================================================================

本文件是**独立新增**的第五个节点，不改动、不继承、不覆盖任何已有节点
（``LoadImageHervinai`` / ``LoadAudioHervinai`` / ``LoadVideoHervinai`` /
``BatchImagesEmptyHervinai``）。删掉本目录仍然等于完全卸载。

功能
----
输入一个 ``VIDEO``（可选）和一张 ``IMAGE``（可选），输出四路：

=====================  ======  ==========================================
端口                   类型    说明
=====================  ======  ==========================================
``video``              VIDEO   **按配置重建**的视频（帧数 / 帧率与 ``images`` 一致，**无音轨**）
``images``             IMAGE   按配置抽出的帧 + 可选的那张图片，**单个批次** ``[N,H,W,C]``
``audio``              AUDIO   抽取窗口内的音轨（视频没音轨时是 ``None``）
``fps``                FLOAT   抽出的帧的**内容帧率**，供下游保持原速
=====================  ======  ==========================================

核心的官方节点 ``GetVideoComponents`` 只能一次性解出**全部**帧
（10 秒 30fps 的 1080p 视频 = 300 帧 × 24MB ≈ 7.4 GB），
既没有帧数上限，也没有帧率控制、也没有隔帧取、也不能跳过开头、
也不能改输出尺寸。本节点补上这几个控制，外加一张图片入口。

配置参数
------------
=====================  ======  ==========================================
参数                   默认    含义
=====================  ======  ==========================================
``max_frames``         30      最多抽多少帧。``0`` = 不限
``fps``                24      目标帧率。``0`` = 保持源帧率；其它值 = 重采样
``select_every_nth``   1       隔几帧取一帧。``1`` = 全取
``skip_first_frames``  0       跳过开头的帧数
``custom_width``       0       目标宽度。``0`` = 保持原始宽度
``custom_height``      0       目标高度。``0`` = 保持原始高度
``custom_length``      0       目标**长边**。``0`` = 不启用长边模式
=====================  ======  ==========================================

.. note::

   ``skip_first_frames`` / ``custom_width`` / ``custom_height`` /
   ``custom_length`` 放在**最后**是有意的：
   ComfyUI 的 ``widgets_values`` 是按**位置**读的数组，
   插在中间会让老工作流里存的 ``select_every_nth`` 被当成
   ``skip_first_frames``，而隔帧取悄悄变回默认值 1——
   行为直接变了。放最后则老工作流读不到它们，保持默认值。

缩放（custom_width / custom_height / custom_length）
---------------------------------------------------
与本包 ``LoadVideoHervinai`` 的缩放参数**完全同一套实现**
（同一个 ``hervinai_frame_utils`` 模块），语义与 VHS 对齐：

- 三个都不填 → 不缩放；
- 只填 ``custom_width`` → 高度按**原比例**算；
- 只填 ``custom_height`` → 宽度按**原比例**算；
- 两个都填 → 强制拉伸；
- **填 ``custom_length``（长边）** → 按长边缩放，短边按**原比例**算。

⚠️ **长边优先**：``custom_length > 0`` 时忽略 ``custom_width`` /
``custom_height``。

缩放**在抽帧之后、重建视频之前**做，所以 ``images`` 口和
``video`` 口的尺寸**完全一致**。**帧数不变**，只改空间尺寸；
音轨与分辨率无关，不受影响。

图片输入（image）
-----------------
除视频外还接受**一张图片**（``image`` 口，可空）：

- **只接图片、没接视频** → 这张图当**单帧素材**处理，
  ``images`` 输出它（经过缩放），``video`` / ``audio`` / ``fps`` 输出 ``None``；
- **两个都接** → ``images`` 批次 = ``[图片][视频帧]``，
  图片排在**前面**（占第 0 行）。图片按**同一套缩放规则**处理，
  之后与视频帧**补边合并**成单一批次（不拉伸、不变形，
  与本包 ``BatchImagesEmptyHervinai`` 的补边语义一致）。

处理顺序与 VHS / 本包 ``LoadVideoHervinai`` 完全一致::

    跳过开头 → 重采样帧率 → 隔帧取 → 帧数封顶 → 缩放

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

视频那一路是**按配置重建**的
------------------------------
``video`` 输出**不再原样透传**，而是用抽出来的帧重新构造一个 VIDEO 对象，
所以它的帧数、帧率、**尺寸**与 ``images`` **完全一致**——
下游拿到的视频就是"按 max_frames / fps / select_every_nth /
custom_width / custom_height 配置后的视频"。

用核心的 ``InputImpl.VideoFromComponents`` 重建（核心 ``Create Video``
节点用的是同一个类）。

重建**故意不带音轨**：原音轨是完整长度，编码进容器后会把输出视频的
时长拉回**原始时长**，而不是"抽帧后"的时长——那样 video 口就跟配置
对不上了。要音轨请走单独的 ``audio`` 口。

重建是**懒**的：``VideoFromComponents.__init__`` 只存张量，
真正编码发生在下游调用 ``save_to()`` 时（比如 ``Save Video`` 节点），
本节点自己不编码，所以不占额外时间、也不产生临时文件。

重建后保留源视频的位深与色彩空间（``bit_depth`` / ``color_space`` /
``chroma_subsampling``），避免 HDR 被当成 sRGB 处理。

空输入 / 空输出
---------------
``video`` 没连、或者连过来的上游输出是 ``None`` 时，
``video`` / ``images`` / ``audio`` / ``fps`` **全部输出 None**，不报错。
这正是本包存在的意义：没有素材的支路直接断开，而不是中断整条流水线。

抽帧失败（视频损坏等）时也是降级而不是崩溃：
``images`` 输出 ``None``，``video`` 也输出 ``None``（没有帧就没法重建）。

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

import importlib.util
import logging
import os
from fractions import Fraction

logger = logging.getLogger("hervinai-none")
LOG_TAG = "[hervinai-none]"

# 默认值（与用户约定的接口一致）
_DEFAULT_MAX_FRAMES = 30
_DEFAULT_FPS = 24.0
_DEFAULT_SKIP_FIRST_FRAMES = 0
_DEFAULT_SELECT_EVERY_NTH = 1
_DEFAULT_CUSTOM_WIDTH = 0
_DEFAULT_CUSTOM_HEIGHT = 0
_DEFAULT_CUSTOM_LENGTH = 0


def _import_frame_utils():
    """导入帧缩放工具，返回 ``(target_size, scale_frames)``。

    与抽帧流水线同一个套路——**三种方式依次试**：

    1. ``from .hervinai_frame_utils import ...``——正常情况（作为包加载）；
    2. ``from hervinai_frame_utils import ...``——被当成独立模块、
       且包目录在 ``sys.path`` 里时；
    3. **按文件路径加载**——离线测试常用
       ``spec_from_file_location`` 直接加载本文件，
       这时既没有 parent package、``sys.path`` 里也没有包目录，
       前两种都会失败。

    第 3 种是兜底，保证**任何加载方式下缩放功能都可用**。

    全都失败时返回 ``(None, None)``，调用方降级成"不缩放"，
    不让整个节点挂掉。
    """
    try:
        from .hervinai_frame_utils import target_size, scale_frames
        return (target_size, scale_frames)
    except Exception:
        pass

    try:
        from hervinai_frame_utils import target_size, scale_frames
        return (target_size, scale_frames)
    except Exception:
        pass

    try:
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "hervinai_frame_utils.py"
        )
        spec = importlib.util.spec_from_file_location(
            "hervinai_frame_utils_standalone", path
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return (mod.target_size, mod.scale_frames)
    except Exception as exc:
        logger.warning(
            "%s GetVideoComponentHervinai 无法导入缩放工具，"
            "custom_width / custom_height 将不生效：%s", LOG_TAG, exc,
        )
        return (None, None)


# 帧缩放工具（与 LoadVideoHervinai 共用**同一份**实现）。
#
# 放在独立文件里是因为它**零重依赖**——本模块不能因为
# "抽帧模块加载失败"就连缩放功能一起没有。
_target_size, _scale_frames = _import_frame_utils()

# 测试注入口：离线测试可以往这里塞一个抽帧函数，签名与
# ``_extract_video_components`` 一致：
#     (video, max_frames, skip_first_frames, select_every_nth, force_rate)
#     -> (images, audio)
# 生产环境保持 None，走正常路径。
VIDEO_EXTRACTOR = None

# 测试注入口：离线测试可以往这里塞一个"补边合并"函数，
# 签名与 ``_merge_pad`` 一致：``(list_of_tensors) -> tensor``。
# 生产环境保持 None，走正常路径。
IMAGE_MERGER = None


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


def _degraded_extract(video, max_frames: int, select_every_nth: int, fps: float,
                       skip_first_frames: int = 0):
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

    # 跳过开头（与正常路径同一套顺序：跳过 → 重采样 → 隔帧 → 封顶）
    if skip_first_frames > 0:
        try:
            images = images[skip_first_frames:]
        except Exception:
            pass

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


def _resize_images(images, custom_width, custom_height, custom_length=0):
    """按 ``custom_width`` / ``custom_height`` / ``custom_length`` 缩放帧序列。

    语义与本包的 ``LoadVideoHervinai`` **完全一致**（同一个
    ``hervinai_frame_utils`` 实现）：

    - 三个都不填 → 不缩放；
    - 只填宽度 → 高度按原比例算；
    - 只填高度 → 宽度按原比例算；
    - 两个都填 → 强制拉伸；
    - **填长边** → 按长边缩放，短边按原比例算（**长边优先**）。

    **帧数不变**，只改空间尺寸。缩放失败（工具不可用 / 形状不对）
    时返回原张量，不让整个节点失败。
    """
    if images is None:
        return None

    if _target_size is None or _scale_frames is None:
        return images

    try:
        h = int(images.shape[1])
        w = int(images.shape[2])
    except Exception:
        return images

    try:
        tw, th = _target_size(w, h, custom_width, custom_height, custom_length)
    except Exception:
        return images

    if not tw or not th:
        return images

    try:
        return _scale_frames(images, tw, th)
    except Exception as exc:
        logger.warning(
            "%s GetVideoComponentHervinai 缩放失败（%s），保持原尺寸。",
            LOG_TAG, exc,
        )
        return images


def _as_batch(tensor):
    """把 IMAGE 张量统一成 4 维 ``[N,H,W,C]``。

    单张图是 3 维 ``[H,W,C]`` → 补成 ``[1,H,W,C]``。
    """
    if tensor is None:
        return None
    try:
        shape = getattr(tensor, "shape", None)
        if shape is None:
            return None
        ndim = getattr(tensor, "ndim", len(shape))
        if ndim == 3:
            return tensor.unsqueeze(0)
        return tensor
    except Exception:
        return None


def _merge_pad(tensors):
    """把多路 IMAGE 张量**补边对齐**后拼成单一批次 ``[N,H,W,C]``。

    **不缩放**：每张图保持原始像素与比例，只在右 / 下补零边到全局
    最大宽高（通道数也取最大）。与本包 ``BatchImagesEmptyHervinai``
    的补边语义**一致**。

    惰性 import torch：离线测试可以用 ``IMAGE_MERGER`` 注入替代实现。
    """
    items = [t for t in tensors if t is not None]
    if not items:
        return None
    if len(items) == 1:
        return items[0]

    import torch

    max_h = max(int(t.shape[1]) for t in items)
    max_w = max(int(t.shape[2]) for t in items)
    max_c = max(int(t.shape[3]) for t in items)

    padded = []
    for t in items:
        b = int(t.shape[0])
        h = int(t.shape[1])
        w = int(t.shape[2])
        c = int(t.shape[3])
        if h == max_h and w == max_w and c == max_c:
            padded.append(t)
            continue
        out = torch.zeros((b, max_h, max_w, max_c), dtype=t.dtype, device=t.device)
        out[:, :h, :w, :c] = t
        padded.append(out)
    return torch.cat(padded, dim=0)


def _build_video(images, frame_rate, source_video):
    """用抽出来的帧重建一个 VIDEO 对象。

    用核心的 ``InputImpl.VideoFromComponents``——核心 ``Create Video``
    节点用的就是同一个类。

    **故意不带音轨**（``audio=None``）：音轨是原视频的完整长度，
    编码进容器后会把输出视频的时长拉回**原始时长**，而不是
    "抽帧后"的时长。那样 video 口就和配置对不上了。
    要音轨请走单独的 ``audio`` 口。

    **重建是懒的**：``__init__`` 只存张量，真正编码发生在下游调用
    ``save_to()`` 时（比如 ``Save Video`` 节点）。本节点自己不编码，
    所以不占额外时间、也不产生临时文件。

    保留源视频的位深与色彩空间，避免 HDR 被当成 sRGB 处理。

    返回重建好的 VIDEO 对象；失败返回 ``None``。
    """
    if images is None:
        return None

    try:
        from comfy_api.latest import InputImpl, Types
    except Exception as exc:
        logger.warning("%s 无法导入 VideoFromComponents：%s", LOG_TAG, exc)
        return None

    try:
        fps = Fraction(float(frame_rate)) if frame_rate else Fraction(1)
    except Exception:
        fps = Fraction(1)

    # 尽量保留源视频的位深与色彩空间
    bit_depth = 8
    color_space = "sRGB"
    chroma_subsampling = None
    if source_video is not None:
        for getter, setter in (
            ("get_bit_depth", "bit_depth"),
            ("get_color_space", "color_space"),
            ("get_chroma_subsampling", "chroma_subsampling"),
        ):
            try:
                value = getattr(source_video, getter, None)
                if callable(value):
                    value = value()
                if value is not None:
                    if setter == "bit_depth":
                        bit_depth = int(value)
                    elif setter == "color_space":
                        color_space = str(value)
                    else:
                        chroma_subsampling = value
            except Exception:
                pass

    try:
        # audio 故意不给：带音轨会让输出时长变回原始时长。
        return InputImpl.VideoFromComponents(
            Types.VideoComponents(images=images, frame_rate=fps),
            bit_depth=bit_depth,
            color_space=color_space,
            chroma_subsampling=chroma_subsampling,
        )
    except Exception as exc:
        logger.warning("%s 重建 VIDEO 失败：%s", LOG_TAG, exc)
        return None


class GetVideoComponentHervinai:
    """视频拆分：VIDEO 进，VIDEO + IMAGE + AUDIO + FPS 出，空输入不出错。"""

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
                # ⚠️ 必须放在**最后**：ComfyUI 的 ``widgets_values`` 是按
                # **位置**读的数组。插在中间会让老工作流里的
                # ``[max_frames, fps, select_every_nth]`` 变成
                # ``[max_frames, fps, skip_first_frames]``——
                # 老的 select_every_nth 被当成 skip，且 select 悄悄
                # 变回默认值 1，行为直接变了。放最后则老工作流读不到
                # 新的那项，它保持默认值 0。
                "skip_first_frames": ("INT", {
                    "default": _DEFAULT_SKIP_FIRST_FRAMES,
                    "min": 0,
                    "max": 1000000,
                    "step": 1,
                    "display": "number",
                }),
                # ⚠️ 同样必须放在**最后**：widgets_values 是按位置读的。
                # 只填一个维度时另一个按原比例自动算（VHS 语义）。
                "custom_width": ("INT", {
                    "default": _DEFAULT_CUSTOM_WIDTH,
                    "min": 0,
                    "max": 16384,
                    "step": 1,
                    "display": "number",
                }),
                "custom_height": ("INT", {
                    "default": _DEFAULT_CUSTOM_HEIGHT,
                    "min": 0,
                    "max": 16384,
                    "step": 1,
                    "display": "number",
                }),
                # ⚠️ 同样必须放在**最后**：widgets_values 是按位置读的。
                #
                # 长边模式：把视频分辨率的**长边**设成这个值，
                # 短边按原比例自动算。
                # ⚠️ **长边优先**——填了它，custom_width / custom_height
                # 会被忽略（长边是"最粗"的约束，同时决定两个维度）。
                "custom_length": ("INT", {
                    "default": _DEFAULT_CUSTOM_LENGTH,
                    "min": 0,
                    "max": 16384,
                    "step": 1,
                    "display": "number",
                }),
            },
            "optional": {
                "video": ("VIDEO",),
                # 单张图片（可空）。只接图片没接视频时，
                # 这张图当单帧素材处理。
                "image": ("IMAGE",),
            },
        }

    RETURN_TYPES = (
        "VIDEO",   # video             按配置重建的视频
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
        "skip_first_frames（跳过开头多少帧，默认 0）、"
        "select_every_nth（隔几帧取一帧，默认 1）配置抽帧；"
        "custom_width / custom_height（默认 0 = 保持原始尺寸）"
        "控制输出尺寸，只填一个时另一个按原比例自动算；"
        "images 是单个批次，下游一次收全部帧；"
        "video 按同一配置重建（帧数/帧率/尺寸与 images 一致，不带音轨以免时长变回原长）；"
        "空输入全部输出 None。"
    )

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        # 什么都不校验：空输入本来就是本节点的合法状态。
        return True

    @staticmethod
    def _extract(video, max_frames: int, select_every_nth: int, fps: float,
                 skip_first_frames: int = 0):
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
                    skip_first_frames=skip_first_frames,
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

        return _degraded_extract(video, max_frames, select_every_nth, fps,
                                 skip_first_frames)

    def run(self, video=None, image=None,
            max_frames=_DEFAULT_MAX_FRAMES,
            fps=_DEFAULT_FPS,
            skip_first_frames=_DEFAULT_SKIP_FIRST_FRAMES,
            select_every_nth=_DEFAULT_SELECT_EVERY_NTH,
            custom_width=_DEFAULT_CUSTOM_WIDTH,
            custom_height=_DEFAULT_CUSTOM_HEIGHT,
            custom_length=_DEFAULT_CUSTOM_LENGTH):
        # ---- 参数归一化（用户可能填了奇怪的值）----
        max_frames = _safe_int(max_frames, _DEFAULT_MAX_FRAMES)
        if max_frames < 0:
            max_frames = 0

        fps = _safe_float(fps, _DEFAULT_FPS)
        if fps < 0:
            fps = 0.0

        skip_first_frames = _safe_int(skip_first_frames, _DEFAULT_SKIP_FIRST_FRAMES)
        if skip_first_frames < 0:
            skip_first_frames = 0

        select_every_nth = _safe_int(select_every_nth, _DEFAULT_SELECT_EVERY_NTH)
        if select_every_nth < 1:
            select_every_nth = 1

        custom_width = _safe_int(custom_width, _DEFAULT_CUSTOM_WIDTH)
        if custom_width < 0:
            custom_width = 0

        custom_height = _safe_int(custom_height, _DEFAULT_CUSTOM_HEIGHT)
        if custom_height < 0:
            custom_height = 0

        custom_length = _safe_int(custom_length, _DEFAULT_CUSTOM_LENGTH)
        if custom_length < 0:
            custom_length = 0

        # ---- 空输入：全部输出 None，不报错 ----
        #
        # video 和 image **都是可空**的，两个都没接才真的没素材。
        has_image = not _is_empty_tensor(image)
        if video is None and not has_image:
            return (None, None, None, None)

        # ---- 抽帧 + 音轨（没接视频时没有帧、没有音轨）----
        if video is not None:
            video_frames, audio = self._extract(video, max_frames,
                                                select_every_nth, fps,
                                                skip_first_frames)
        else:
            video_frames, audio = (None, None)

        # ---- 缩放（在抽帧之后、重建视频之前）----
        #
        # 必须**先缩放再重建 video**：重建用的就是视频帧，
        # 这样 video 口和 images 口里的视频帧尺寸才一致。
        #
        # 缩放**不影响音轨**（音轨与分辨率无关）。
        video_frames = _resize_images(video_frames, custom_width, custom_height,
                                      custom_length)

        # ---- 图片：同一套缩放规则 ----
        #
        # 图片按**它自己的**原始尺寸套用同一组参数（长边/宽高）。
        scaled_image = _resize_images(_as_batch(image), custom_width,
                                      custom_height, custom_length)

        # ---- images 批次 = [图片][视频帧] ----
        #
        # 图片排在**前面**（占第 0 行）。两者尺寸不同时**补边**合并
        # （不拉伸、不变形），与本包 BatchImagesEmptyHervinai 一致。
        if scaled_image is not None and video_frames is not None:
            merger = IMAGE_MERGER if IMAGE_MERGER is not None else _merge_pad
            try:
                images = merger([scaled_image, video_frames])
            except Exception as exc:
                logger.warning(
                    "%s 合并图片与视频帧失败（%s），退回只用视频帧。",
                    LOG_TAG, exc,
                )
                images = video_frames
        elif scaled_image is not None:
            images = scaled_image
        else:
            images = video_frames

        # ---- 内容帧率 ----
        #
        # 真正重采样到目标帧率的前提是"源帧率已知"（源帧率未知时
        # 抽帧流水线不会重采样，帧还是源帧率）。所以这里要用
        # 同一个判据，不能只看用户填的 fps。
        src_fps = _source_fps(video)
        resampled = fps > 0 and src_fps > 0
        base_rate = fps if resampled else src_fps
        out_fps = (base_rate / select_every_nth) if base_rate > 0 else None

        # ---- video：按配置重建 ----
        #
        # 不再原样透传：用抽出来的帧重新构造 VIDEO，帧数 / 帧率与
        # images 完全一致，下游拿到的就是"配置后的视频"。
        # 重建**不带音轨**：原音轨是完整长度，带上会把输出时长拉回
        # 原始时长，就和配置对不上了。要音轨走 audio 口。
        #
        # ⚠️ 重建**只用视频帧**，**不把图片混进去**——
        # 否则视频会多出一帧、时长也变不对。
        # 所以只有视频帧（没有图片）时，images 口和 video 口的
        # 尺寸才严格一致；接了图片时 images 是补边后的合并批次。
        out_video = _build_video(video_frames, out_fps, video)

        # ⚠ 返回顺序必须与 RETURN_TYPES / RETURN_NAMES **严格一致**：
        #   0 video  1 images  2 audio  3 fps
        # 前端按槽位下标取返回值，顺序错了会张冠李戴。
        return (
            out_video,  # video  按配置重建的视频（只用视频帧）
            images,     # images 单一批次 [图片][视频帧]
            audio,      # audio  抽取窗口内的音轨
            out_fps,    # fps    内容帧率
        )


NODE_CLASS_MAPPINGS = {
    "GetVideoComponentHervinai": GetVideoComponentHervinai,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GetVideoComponentHervinai": "Get Video Component Hervinai 空输入安全视频拆分",
}

logger.info(
    "%s GetVideoComponentHervinai 已注册（V1，VIDEO 进 VIDEO+IMAGE+AUDIO+FPS 出，"
    "max_frames=%d / fps=%s / skip_first_frames=%d / select_every_nth=%d / "
    "custom_width=%d / custom_height=%d，全空输出 None）",
    LOG_TAG, _DEFAULT_MAX_FRAMES, _DEFAULT_FPS, _DEFAULT_SKIP_FIRST_FRAMES,
    _DEFAULT_SELECT_EVERY_NTH, _DEFAULT_CUSTOM_WIDTH, _DEFAULT_CUSTOM_HEIGHT,
)
