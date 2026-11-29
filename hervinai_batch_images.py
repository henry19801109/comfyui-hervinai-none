"""
BatchImagesEmptyHervinai —— 空输入安全的多图 / 视频 / 音频汇聚节点
=================================================================

本文件是**独立新增**的第四个节点，不改动、不继承、不覆盖前三个节点
（LoadImageHervinai / LoadAudioHervinai / LoadVideoHervinai）的任何代码。

功能
----
- 多图输入：``image0`` / ``image1`` 起步，前端在最后一个插槽被连上时
  自动新增 ``image2`` / ``image3`` / … / ``imageN``（见 web/hervinai_none.js
  里的 ``hervinai-none.batch-dynamic-inputs`` 扩展）。
- 多视频输入：``video0`` / ``video1`` / ``video2``（VIDEO 类型），
  抽出的帧并入图像批次。
- 多音频输入：``audio0`` / ``audio1`` / ``audio2``（AUDIO 类型），纯透传。
- 全部输入都可以是空的，节点不报错。

输出
----
===================  ==============  ==========================================
端口                   类型            说明
===================  ==============  ==========================================
``images``             IMAGE（批次）   所有输入图**补边对齐后拼成单一批次**
                                     ``[N, H, W, C]``，**不缩放**（像素不变形，
                                     只是空白补边）。下游一次收全部图。
``audio``              AUDIO           ``audio0`` 原样透传；没接就是 ``None``。
``video``              VIDEO           ``video0`` 原样透传；没接就是 ``None``。
``audio1`` / ``audio2``  AUDIO         第 2/3 路音频原样透传；没接是 ``None``。
``video1`` / ``video2``  VIDEO         第 2/3 路视频原样透传；没接是 ``None``。
``image_count``        INT             批次里**图片占的行数**（不含视频帧）。
``video0_count``       INT             ``video0`` 贡献的帧数。
``video1_count``       INT             ``video1`` 贡献的帧数。
``video2_count``       INT             ``video2`` 贡献的帧数。
===================  ==============  ==========================================

批次里的布局是**固定的、可算的**::

    [图片 × image_count][video0 帧 × video0_count]
                      [video1 帧 × video1_count]
                      [video2 帧 × video2_count]

所以下游能算出每一段视频帧的下标区间，不用再拆成列表。

为什么 IMAGE 用「补边合并的单一批次」而不是「列表输出」
------------------------------------------------------
ComfyUI 节点之间传的 IMAGE 是 torch 张量（不是 base64——base64 只出现在
保存 / 预览传输那一步）。

早先版本用 ``OUTPUT_IS_LIST = (True, ...)`` 让每张图独立一项、不合并。
但列表输出会触发核心的**按项映射**（``_async_map_node_over_list`` 逐下标
切片）：下游节点**每张图单独执行一次**。接 LLM 时就变成"一次理解一张、
分开输出"，而不是"一次看全部图"。用户实测后要求改为一起输出。

所以现在**所有输出口**都是 ``OUTPUT_IS_LIST = (False,) * 11``，``images`` 是
**单个**批次张量：把所有输入图（含视频抽出的帧）按序拼成 ``[N, H, W, C]``。
不同尺寸的图要拼进同一个批次必须对齐宽高，这里用**补边（pad）而非缩放**：
每张图保持原始像素与比例，只在右 / 下补零边到全局最大宽高。
这样下游 LLM / 采样器一次收到全部图，且每张图不变形。

- 全空时返回 ``None``（与本包其它加载节点的空输入语义一致）。
- 只有一路输入时原样返回该张量，不做多余复制。

多路视频 / 音频
--------------
``video0..2`` / ``audio0..2`` 各自独立。ComfyUI 的列表输出要求值本身是
list，而 AUDIO 是字典、VIDEO 是对象，都**没法走列表输出**——所以每个输出口
保持单值，``video1`` / ``video2`` / ``audio1`` / ``audio2`` 各自对应一路、
原样透传（没接就是 ``None``），**接了的东西不会被悄悄丢掉**。

视频帧除了并进 ``images``，还要能分辨出哪些是视频帧。批次是一个张量，
行内没法打标记，所以用**计数输出口**把布局暴露出去：
``image_count`` 是图片占的**行数**（不含视频帧），``video0_count`` 等是各路
视频贡献的帧数。任何一段的下标都能由此算出。

> 计数一律按**行数**，不按**输入源个数**。一个 image 输入本身可能就是一个
> 批次（``LoadVideoHervinai`` 的 IMAGE 输出、核心 ``Batch Images`` 的输出），
> 它占多行；按个数统计会算少、布局的下标区间全错。
> 四个计数口之和恒等于 ``images`` 批次的总行数。

> 计数口**刻意用 INT 而不是 INT 列表**：INT 列表就是列表输出，
> 下游会被按项映射逐个执行——那正是 v1.0.4 刚修掉的问题。
> 四个独立 INT 口既不触发逐项执行，又足够还原整个布局。

实现风格
--------
用 V1 写法（``INPUT_TYPES`` + 实例方法），**不继承核心类**：

- 动态输入 ``image2..imageN`` 不在 ``INPUT_TYPES`` 里声明也没关系——
  核心 ``get_input_data`` 对**已连线**的输入即使查不到声明也会从上游
  缓存取值（``is_link(input_data) and not input_info`` 分支），
  所以用 ``**kwargs`` 就能收到。
- 不继承核心 V3 类就完全绕开了 classproperty 缓存继承陷阱
  （见 topics/03，症状是 ``list index out of range``）。
"""

import logging
import re

logger = logging.getLogger("hervinai-none")
LOG_TAG = "[hervinai-none]"

# 动态图像输入的名字规则：image0 / image1 / image2 / …
_IMAGE_INPUT_RE = re.compile(r"^image(\d+)$")

# 视频抽帧的默认上限（内存保护阀，与 LoadVideoHervinai 一致）。
# 一帧 1080p RGB float32 ≈ 24MB，全部解码很容易爆内存。
_DEFAULT_MAX_FRAMES = 16

# 测试注入口：离线测试可以往这里塞一个抽帧函数。
# 生产环境保持 None，走下面的 _video_frames() 正常路径。
VIDEO_EXTRACTOR = None

# 测试注入口：离线测试可以往这里塞一个合并函数（不依赖真 torch）。
# 生产环境保持 None，走下面的 _merge_pad() 正常路径。
IMAGE_MERGER = None


def _is_empty_image(value) -> bool:
    """IMAGE 张量是否视为空。

    None 是空；核心抽不出帧时给的是 ``torch.zeros(0, 0, 0, 3)``
    这样的 0 帧张量，也算空（与 LoadVideoHervinai 的处理一致）。
    不 import torch——只做鸭子类型判断，离线测试不需要真 torch。
    """
    if value is None:
        return True
    shape = getattr(value, "shape", None)
    if shape is None:
        # 不是张量（异常情况）：不当空处理，交给下游报错，
        # 这里不吞真实数据。
        return False
    try:
        return len(shape) == 0 or shape[0] == 0
    except Exception:
        return False


def _empty_audio(audio):
    """音频透传前的最小检查：None / 空 waveform 一律归一成 None。"""
    if audio is None:
        return None
    if isinstance(audio, dict) and audio.get("waveform") is None:
        return None
    return audio


def _video_frames(video, max_frames: int):
    """从 VIDEO 对象抽帧。优先复用 LoadVideoHervinai 的抽帧流水线。

    复用 ``_extract_video_components``（跳过开头 → 帧率 → 隔帧取 →
    帧数封顶，解码窗口按需裁剪）而不是自己重写——那条流水线已经过
    75 项离线测试 + 用户实机验证。

    导入放在函数里（惰性）：
    - 避免模块顶层 import 把整个包绑在一起——本文件加载失败不该
      影响前三个节点，反之亦然（降级哲学，见 topics/01）。
    - 离线测试没有 ComfyUI 运行时，顶层 import 会炸。

    万一复用不了（极端裁剪版安装），退回到核心 ``get_components()``
    直抽 + 截断。退化路径会解码更多帧，但功能不丢。
    """
    if video is None:
        return None

    extractor = VIDEO_EXTRACTOR
    if extractor is None:
        try:
            from .hervinai_none_nodes import _extract_video_components
            extractor = _extract_video_components
        except Exception:
            extractor = None

    if extractor is not None:
        try:
            images, _audio = extractor(video, max_frames)
            return images
        except Exception as exc:
            logger.warning(
                "%s BatchImagesEmptyHervinai 复用抽帧流水线失败，"
                "退回核心 get_components：%s", LOG_TAG, exc,
            )

    # 退化路径：核心一次解码，手动截断。
    try:
        components = video.get_components()
        images = getattr(components, "images", None)
    except Exception as exc:
        logger.warning(
            "%s BatchImagesEmptyHervinai 视频抽帧失败，按空处理：%s",
            LOG_TAG, exc,
        )
        return None

    if images is None:
        return None
    if max_frames and max_frames > 0:
        try:
            images = images[:max_frames]
        except Exception:
            pass
    return images


def _row_count(tensor) -> int:
    """一个 IMAGE 张量在批次里占多少行。

    张量形状是 ``[N, H, W, C]``，N 就是行数。
    拿不到就当 0（不 import torch，只做鸭子类型判断）。

    ⚠️ 计数口径必须是**行数**，不能是**输入源个数**：
    一个 image 输入本身可能就是批次（比如 LoadVideoHervinai 的 IMAGE 输出、
    核心 Batch Images 的输出），它占 N 行而不是 1 行。
    图片和视频两边都用这个函数，批次布局的下标区间才准。
    """
    shape = getattr(tensor, "shape", None)
    if not shape:
        return 0
    try:
        ndim = getattr(tensor, "ndim", len(shape))
        if ndim == 3:
            # 单张图 [H,W,C] → 占 1 行（与 _merge_pad 里的 unsqueeze(0) 一致）
            return 1
        return int(shape[0])
    except Exception:
        return 0


def _merge_pad(items):
    """把多路 IMAGE 张量补边对齐后拼成单一批次 ``[N, H, W, C]``。

    **不缩放**：每张图保持原始像素与比例，只在右 / 下补零边到全局最大
    宽高（通道数也取最大，不足补零）。这样不同尺寸的图能共存于一个批次，
    下游 LLM / 采样器一次收全部图，且每张图不变形。

    惰性 import torch：离线测试没有真 torch，可通过 ``IMAGE_MERGER``
    注入替代实现；生产环境走这里。
    """
    import torch

    tensors = []
    for t in items:
        if getattr(t, "ndim", len(getattr(t, "shape", ()))) == 3:
            t = t.unsqueeze(0)
        tensors.append(t)

    if len(tensors) == 1:
        return tensors[0]

    max_h = max(t.shape[1] for t in tensors)
    max_w = max(t.shape[2] for t in tensors)
    max_c = max(t.shape[3] for t in tensors)

    padded = []
    for t in tensors:
        b, h, w, c = t.shape
        if h == max_h and w == max_w and c == max_c:
            padded.append(t)
            continue
        out = torch.zeros((b, max_h, max_w, max_c), dtype=t.dtype, device=t.device)
        out[:, :h, :w, :c] = t
        padded.append(out)
    return torch.cat(padded, dim=0)


class BatchImagesEmptyHervinai:
    """多图 / 视频 / 音频汇聚，全部输入可空，不报错。"""

    @classmethod
    def INPUT_TYPES(cls):
        # 全部 optional：一个刚拖上画布、什么都没连的节点也是合法的。
        # image2..imageN 由前端动态添加，后端用 **kwargs 接收。
        return {
            "required": {},
            "optional": {
                "image0": ("IMAGE",),
                "image1": ("IMAGE",),
                "video0": ("VIDEO",),
                "video1": ("VIDEO",),
                "video2": ("VIDEO",),
                "audio0": ("AUDIO",),
                "audio1": ("AUDIO",),
                "audio2": ("AUDIO",),
                "max_frames": ("INT", {
                    "default": _DEFAULT_MAX_FRAMES,
                    "min": 0,
                    "max": 16384,
                    "step": 1,
                    "display": "number",
                }),
            },
        }

    RETURN_TYPES = (
        "IMAGE",   # images        单一批次
        "AUDIO",   # audio         audio0 透传
        "VIDEO",   # video         video0 透传
        "AUDIO",   # audio1        audio1 透传
        "AUDIO",   # audio2        audio2 透传
        "VIDEO",   # video1        video1 透传
        "VIDEO",   # video2        video2 透传
        "INT",     # image_count   图片张数（不含视频帧）
        "INT",     # video0_count  video0 贡献的帧数
        "INT",     # video1_count  video1 贡献的帧数
        "INT",     # video2_count  video2 贡献的帧数
    )
    RETURN_NAMES = (
        "images",
        "audio",
        "video",
        "audio1",
        "audio2",
        "video1",
        "video2",
        "image_count",
        "video0_count",
        "video1_count",
        "video2_count",
    )
    # 全部单值输出，绝不用列表输出。
    # images 走单一批次：补边对齐后拼成 [N,H,W,C]，不缩放。
    # 列表输出会让下游按项逐个执行（LLM 一次只看一张）——v1.0.4 已修掉。
    # AUDIO / VIDEO 是对象/字典，也没法走列表输出，各口保持单值。
    # 计数口刻意是 4 个独立 INT，而不是 1 个 INT 列表——
    # INT 列表同样是列表输出，下游会被逐项执行。
    OUTPUT_IS_LIST = (False,) * len(RETURN_TYPES)

    FUNCTION = "run"
    CATEGORY = "hervinai-none"
    DESCRIPTION = (
        "多图 / 多视频 / 多音频汇聚（空输入安全）。"
        "所有图补边对齐后拼成单一批次输出（不缩放、不变形），下游一次收全部图；"
        "视频帧并入批次并用计数口区分；音频与视频各自原样透传；"
        "全部为空时图像 / 音频 / 视频输出 None。"
    )

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        # 接受任意动态输入（image2..imageN 不在 INPUT_TYPES 里）。
        # 什么都不校验：空输入本来就是本节点的合法状态。
        return True

    def run(self, image0=None, image1=None,
            video0=None, video1=None, video2=None,
            audio0=None, audio1=None, audio2=None,
            max_frames=_DEFAULT_MAX_FRAMES, **kwargs):
        try:
            max_frames = int(max_frames)
        except Exception:
            max_frames = _DEFAULT_MAX_FRAMES
        if max_frames < 0:
            max_frames = 0

        # ---- 收集图像：image0 → image1 → image2..N（按数字序）----
        items = []
        declared = (("image0", image0), ("image1", image1))
        dynamic = []
        for key, value in kwargs.items():
            match = _IMAGE_INPUT_RE.match(str(key))
            if match:
                dynamic.append((int(match.group(1)), value))
        dynamic.sort(key=lambda item: item[0])

        for _name, value in list(declared) + [(f"image{n}", v) for n, v in dynamic]:
            if not _is_empty_image(value):
                # 原样收集：不缩放。输入本身是批次就整批并入。
                items.append(value)

        # 图片**行数**：视频帧排在后面，这个数就是图片区段的长度，
        # 批次布局 `[图片×image_count][v0帧][v1帧][v2帧]` 的下标全靠它。
        # ⚠️ 必须按行数统计而不是输入源个数——一个 image 输入本身
        #    可能是批次（占多行），按个数统计会算少、布局全错。
        image_count = sum(_row_count(t) for t in items)

        # ---- 视频：抽帧并入末尾；各路 VIDEO 口原样透传 ----
        videos = (("video0", video0), ("video1", video1), ("video2", video2))
        video_counts = []
        for _name, video in videos:
            if video is None:
                video_counts.append(0)
                continue
            frames = _video_frames(video, max_frames)
            if _is_empty_image(frames):
                video_counts.append(0)
                continue
            items.append(frames)
            video_counts.append(_row_count(frames))

        # ---- 音频：各路纯透传（用户确认：视频有音轨也不自动借用）----
        audio_outs = (
            _empty_audio(audio0),
            _empty_audio(audio1),
            _empty_audio(audio2),
        )
        video_outs = (video0, video1, video2)

        # ---- 图像：补边合并成单一批次；全空 → None ----
        if not items:
            images_out = None
        else:
            merger = IMAGE_MERGER if IMAGE_MERGER is not None else _merge_pad
            images_out = merger(items)

        # ⚠ 返回顺序必须与 RETURN_TYPES / RETURN_NAMES **严格一致**：
        #   0 images  1 audio(a0)  2 video(v0)  3 audio1  4 audio2
        #   5 video1  6 video2  7 image_count
        #   8 video0_count  9 video1_count  10 video2_count
        #   前端按槽位下标取返回值，顺序错了会张冠李戴
        #   （比如槽位 2 声明是 VIDEO 却返回了 AUDIO）。
        return (
            images_out,
            audio_outs[0],   # audio
            video_outs[0],   # video
            audio_outs[1],   # audio1
            audio_outs[2],   # audio2
            video_outs[1],   # video1
            video_outs[2],   # video2
            image_count,
            video_counts[0],
            video_counts[1],
            video_counts[2],
        )


NODE_CLASS_MAPPINGS = {
    "BatchImagesEmptyHervinai": BatchImagesEmptyHervinai,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "BatchImagesEmptyHervinai": "Batch Images Empty Hervinai 空输入安全多图汇聚",
}

logger.info(
    "%s BatchImagesEmptyHervinai 已注册（V1，动态 imageN 输入，"
    "3 路 VIDEO + 3 路 AUDIO，IMAGE 补边合并单一批次 + 计数口区分视频帧）",
    LOG_TAG,
)
