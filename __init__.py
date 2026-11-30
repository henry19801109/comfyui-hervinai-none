"""
comfyui-hervinai-none
入口文件。ComfyUI 加载自定义节点包时会执行本文件，
并从模块级读取 NODE_CLASS_MAPPINGS / NODE_DISPLAY_NAME_MAPPINGS。

另外通过 WEB_DIRECTORY 把 web/ 目录注册到前端，
让前端补丁（默认空输入）生效。
"""

import os

from .hervinai_none_nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

# 第四个节点：BatchImagesEmptyHervinai（独立文件，不改前三个节点）。
# 包在 try/except 里：它加载失败只少这一个节点，前三个照常工作
# （降级哲学，见 topics/01）。
try:
    from .hervinai_batch_images import (
        NODE_CLASS_MAPPINGS as _BATCH_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as _BATCH_DISPLAY_MAPPINGS,
    )
    NODE_CLASS_MAPPINGS = {**NODE_CLASS_MAPPINGS, **_BATCH_CLASS_MAPPINGS}
    NODE_DISPLAY_NAME_MAPPINGS = {
        **NODE_DISPLAY_NAME_MAPPINGS, **_BATCH_DISPLAY_MAPPINGS,
    }
except Exception as _batch_exc:  # pragma: no cover
    import logging
    logging.getLogger("hervinai-none").warning(
        "[hervinai-none] BatchImagesEmptyHervinai 加载失败，"
        "前三个节点不受影响：%s", _batch_exc,
    )

# 第五个节点：GetVideoComponentHervinai（独立文件，不改任何已有节点）。
# 同样是 try/except：它加载失败只少这一个节点，别的照常工作
# （降级哲学，见 topics/01）。
try:
    from .hervinai_video_components import (
        NODE_CLASS_MAPPINGS as _VIDEO_CLASS_MAPPINGS,
        NODE_DISPLAY_NAME_MAPPINGS as _VIDEO_DISPLAY_MAPPINGS,
    )
    NODE_CLASS_MAPPINGS = {**NODE_CLASS_MAPPINGS, **_VIDEO_CLASS_MAPPINGS}
    NODE_DISPLAY_NAME_MAPPINGS = {
        **NODE_DISPLAY_NAME_MAPPINGS, **_VIDEO_DISPLAY_MAPPINGS,
    }
except Exception as _video_exc:  # pragma: no cover
    import logging
    logging.getLogger("hervinai-none").warning(
        "[hervinai-none] GetVideoComponentHervinai 加载失败，"
        "其余节点不受影响：%s", _video_exc,
    )

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

# 便于在 ComfyUI 的自定义节点列表 / 日志里识别本包
__version__ = "1.0.0"

# 前端扩展目录：ComfyUI 会把这里的内容挂到 web/ 目录下供前端加载
WEB_DIRECTORY = "./web"
