"""
comfyui-hervinai-none —— 帧缩放工具（共享）
==============================================

这个文件只放**两个**跟抽帧流水线无关的纯函数：

- ``_target_size(width, height, custom_width, custom_height)``
  按 VHS 语义算出目标尺寸；
- ``_scale_frames(images, width, height)``
  把帧序列缩放到指定尺寸。

为什么要单独一个文件
--------------------
``LoadVideoHervinai``（在 ``hervinai_none_nodes.py``）和
``GetVideoComponentHervinai``（在 ``hervinai_video_components.py``）
**都要**缩放功能，而两者的语义必须**一字不差**——不然同一个视频
走两个节点得到不同尺寸，属���最难查的那类 bug。

但 ``hervinai_none_nodes.py`` 顶层 ``import folder_paths``，
在离线测试里它经常是被单独加载的；让 ``hervinai_video_components.py``
依赖它才能缩放，等于把"能不能缩放"绑死在"抽帧模块能不能加载"上
（那个模块加载失败时本节点本来就要能降级活着）。

所以把这两个函数挪到这里：**本文件零重依赖**
（连 torch 都是函数内部才 import），谁都能直接 import。

导入方式（两种都要试，跟抽帧流水线同一个套路）::

    try:
        from .hervinai_frame_utils import _target_size, _scale_frames
    except Exception:
        from hervinai_frame_utils import _target_size, _scale_frames

相对导入在"被当成独立模块加载"时没有 parent package 会抛
``attempted relative import with no known parent package``。

缩放语义（与 VHS 对齐）
----------------------
- 三个都不填（都是 0）→ **不缩放**，保持原始尺寸；
- 只填 ``custom_width`` → 高度按**原比例**算；
- 只填 ``custom_height`` → 宽度按**原比例**算；
- 两个都填 → **强制拉伸**到指定尺寸；
- **填 ``custom_length``（长边）** → 按长边缩放，短边按**原比例**算。

宽高只填一个时保持宽高比（与 VHS 一致）。

⚠️ **长边优先**：``custom_length > 0`` 时忽略 ``custom_width`` /
``custom_height``（长边是"最粗"的约束，同时决定两个维度；
两者冲突时长边说了算）。

⚠️ **结果宽高一定是偶数**（见下面「为什么要对齐到 2」）。

另外两个模块各留了一个**下划线前缀的别名**
（``_target_size`` / ``_scale_frames``），
是为了不破坏已有的内部引用和离线测试。
"""

import logging

logger = logging.getLogger("hervinai-none")
LOG_TAG = "[hervinai-none]"

# 目标宽高对齐到的倍数。
#
# ⚠️ 必须是 **2**，不能是 8。
#
# 2 是 **yuv420p 的硬性要求**（chroma 采样要按 2×2 的块算，
# 宽或高是奇数就没法编码）。核心自己也是这么算的
# （comfy_api/latest/_input_impl/video_types.py）：
#
#     width_alignment  = 2 if pix_fmt.startswith(("yuv420p","yuv422p")) else 1
#     height_alignment = 2 if pix_fmt.startswith("yuv420p") else 1
#
# 8 是某些 VAE / 扩散模型的下采样倍数要求，**视频编码用不上**，
# 而且对齐到 8 会让用户填的 260 变成 264、填 1000 变成 1000（有的变有的不变），
# 属于没必要的偏移。**只对齐到 2**。
_ALIGNMENT = 2



def target_size(width, height, custom_width, custom_height, custom_length=0):
    """按 VHS 的语义算出目标尺寸。

    返回 ``(width, height)``；``(0, 0)`` 表示不用缩放。

    - 三个都 <= 0 → ``(0, 0)``（不缩放）
    - 只给宽度 → 高度 = ``round(height * custom_width / width)``
    - 只给高度 → 宽度 = ``round(width * custom_height / height)``
    - 两个都给 → 拉伸到 ``(custom_width, custom_height)``
    - **给了长边** → 按长边缩放，短边按原比例算（见下）

    ⚠️ **返回的宽高一定都是偶数**（对齐到 2）——
    yuv420p 编码器要求宽高是 2 的倍数，而核心的
    ``VideoFromComponents.save_to()`` **不做任何对齐**，
    直接把张量尺寸塞给编码器，奇数尺寸必然编码失败。
    详见模块 docstring 的「为什么要对齐到 2」。

    对齐方式是**向内取整**（``v - v % 2``），不改变用户填的那个维度
    （只给宽度时，高度被向内取整；宽度保持用户填的值）。

    ⚠️ **长边优先**：``custom_length > 0`` 时**忽略** ``custom_width`` /
    ``custom_height``。长边是"最粗"的约束（它同时决定了两个维度），
    而宽高是"最细"的（只管一个维度）。两者冲突时长边说了算——
    否则用户填了长边却看到宽高生效，会以为长边参数坏了。
    """
    try:
        custom_width = int(custom_width or 0)
    except Exception:
        custom_width = 0
    try:
        custom_height = int(custom_height or 0)
    except Exception:
        custom_height = 0
    try:
        custom_length = int(custom_length or 0)
    except Exception:
        custom_length = 0

    if custom_width <= 0 and custom_height <= 0 and custom_length <= 0:
        return (0, 0)
    if width <= 0 or height <= 0:
        return (0, 0)

    if custom_length > 0:
        # 长边模式：把长边设成 custom_length，短边按原比例算。
        #
        # ⚠️ 先把长边对齐到偶数，再按比例算短边——
        # 这样宽高比才精确（短边算完也要向内取整到偶数）。
        #
        # 横屏（宽 >= 高）→ 长边是宽度；竖屏（高 > 宽）→ 长边是高度。
        if width >= height:
            new_w = _align_even(custom_length)
            new_h = int(round(height * (new_w / width)))
        else:
            new_h = _align_even(custom_length)
            new_w = int(round(width * (new_h / height)))
    elif custom_height <= 0:
        # 只给了宽度 → 高度按原比例
        # ⚠️ 先把**用户填的宽度**对齐，再按比例算高度——
        # 这样"只给一个维度"时宽高比才精确（见下面说明）。
        new_w = _align_even(custom_width)
        new_h = int(round(height * (new_w / width)))
    elif custom_width <= 0:
        # 只给了高度 → 宽度按原比例
        new_h = _align_even(custom_height)
        new_w = int(round(width * (new_h / height)))
    else:
        # 两个都给 → 强制拉伸
        new_w = custom_width
        new_h = custom_height

    new_w = _align_even(max(1, int(new_w)))
    new_h = _align_even(max(1, int(new_h)))
    return (new_w, new_h)


def _align_even(value):
    """把尺寸**向内**取整到 2 的倍数。

    向内取整（``v - v % 2``）而不是就近取整，是为了保证
    缩放后的画面**不会超出**用户要求的尺寸——
    往外取整会让 260 变成 262，超出用户填的值。

    最小值是 2：yuv420p 连 1 都不能编码
    （0 更不行）。输入 <= 0 会被上游挡掉，这里只是兜底。
    """
    try:
        value = int(value)
    except Exception:
        value = 2
    if value <= 0:
        return 2
    aligned = value - (value % _ALIGNMENT)
    return aligned if aligned >= _ALIGNMENT else _ALIGNMENT



def scale_frames(images, width, height):
    """把帧序列缩放到指定尺寸。

    用 torch 的 interpolate（bicubic），与核心 ImageScale 用的
    ``common_upscale`` 走同一套 PyTorch 算子，结果一致。

    帧数**不变**——只改空间尺寸。
    """
    if not width or not height:
        return images
    if images is None:
        return None

    try:
        import torch
    except Exception:
        return images

    try:
        n, h, w, c = images.shape
    except Exception:
        return images

    if h == height and w == width:
        return images

    try:
        # [N,H,W,C] → [N,C,H,W]
        x = images.permute(0, 3, 1, 2).contiguous()
        x = torch.nn.functional.interpolate(
            x, size=(height, width), mode="bicubic", align_corners=False
        )
        # → [N,H,W,C]
        return x.permute(0, 2, 3, 1).contiguous()
    except Exception as exc:
        logger.warning("%s 缩放帧失败（%s），保持原尺寸。", LOG_TAG, exc)
        return images


# 下划线前缀的别名（内部引用 / 离线测试用）。
_target_size = target_size
_scale_frames = scale_frames
