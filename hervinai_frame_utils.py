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
- 两个都不填（都是 0）→ **不缩放**，保持原始尺寸；
- 只填 ``custom_width`` → 高度按**原比例**算；
- 只填 ``custom_height`` → 宽度按**原比例**算；
- 两个都填 → **强制拉伸**到指定尺寸。

与 VHS 的两处差异（都是本包刻意做的）：

1. **不做 8 像素对齐**。VHS 的 ``target_size()`` 会把宽高对齐到 8 的倍数
   （为了编码器兼容），本包不做——对齐会让用户填的 1920 变成 1920、
   但填 1000 变成 1000 之类，容易让人困惑。
2. **宽高只填一个时保持宽高比**（这条与 VHS 一致）。

⚠️ **不做 8 对齐的副作用**：算出来的高度可能是**奇数**
（例如源 1003×567 → 480×271），喂给 yuv420p 编码器会报错。
需要偶数尺寸就把两个都填上（两个都填 = 拉伸）。

另外两个模块各留了一个**下划线前缀的别名**
（``_target_size`` / ``_scale_frames``），
是为了不破坏已有的内部引用和离线测试。
"""

import logging

logger = logging.getLogger("hervinai-none")
LOG_TAG = "[hervinai-none]"


def target_size(width, height, custom_width, custom_height):
    """按 VHS 的语义算出目标尺寸。

    返回 ``(width, height)``；``(0, 0)`` 表示不用缩放。

    - 两个都 <= 0 → ``(0, 0)``（不缩放）
    - 只给宽度 → 高度 = ``round(height * custom_width / width)``
    - 只给高度 → 宽度 = ``round(width * custom_height / height)``
    - 两个都给 → 拉伸到 ``(custom_width, custom_height)``
    """
    try:
        custom_width = int(custom_width or 0)
    except Exception:
        custom_width = 0
    try:
        custom_height = int(custom_height or 0)
    except Exception:
        custom_height = 0

    if custom_width <= 0 and custom_height <= 0:
        return (0, 0)
    if width <= 0 or height <= 0:
        return (0, 0)

    if custom_height <= 0:
        # 只给了宽度 → 高度按原比例
        new_w = custom_width
        new_h = int(round(height * (custom_width / width)))
    elif custom_width <= 0:
        # 只给了高度 → 宽度按原比例
        new_h = custom_height
        new_w = int(round(width * (custom_height / height)))
    else:
        new_w = custom_width
        new_h = custom_height

    new_w = max(1, int(new_w))
    new_h = max(1, int(new_h))
    return (new_w, new_h)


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
