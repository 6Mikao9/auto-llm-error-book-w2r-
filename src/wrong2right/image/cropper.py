"""图像裁剪：按归一化 bbox 裁剪配图。"""

from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image

logger = logging.getLogger("wrong2right.image")

# Qwen-VL 推荐的最佳定位分辨率范围（宽高均在此范围内效果最佳）
RECOMMEND_MIN = 480
RECOMMEND_MAX = 2560


def crop_figure(
    image_path: Path,
    bbox: list[float],
    output_path: Path,
    padding: int = 8,
) -> Path:
    """按归一化 bbox 从原图裁剪配图并保存为 PNG。

    自动兼容两种归一化范围：
    - [0, 1] 浮点数（优先 prompt 要求）
    - [0, 1000] 整数（Qwen-VL 系列历史格式）

    Args:
        image_path: 原图路径
        bbox: [x1, y1, x2, y2]，归一化坐标
        output_path: 裁剪图保存路径
        padding: 四周留白像素，避免裁太紧

    Returns:
        保存后的配图路径

    Raises:
        ValueError: bbox 无效时
    """
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    # 校验 bbox 有效性
    if not bbox or len(bbox) != 4:
        raise ValueError(f"bbox 格式无效: {bbox}，应为 [x1,y1,x2,y2]")
    x1_n, y1_n, x2_n, y2_n = [float(v) for v in bbox]
    if x2_n <= x1_n or y2_n <= y1_n:
        raise ValueError(f"bbox 坐标无效(宽高<=0): {bbox}")

    # 自动判断归一化范围：如果任意坐标 > 1.5，视为 [0,1000] 范围
    max_val = max(abs(x1_n), abs(y1_n), abs(x2_n), abs(y2_n))
    if max_val > 1.5:
        # [0, 1000] 范围，转换为 [0, 1]
        logger.info("检测到 bbox 为 [0,1000] 范围: %s", bbox)
        x1_n, y1_n, x2_n, y2_n = x1_n / 1000, y1_n / 1000, x2_n / 1000, y2_n / 1000
    else:
        logger.info("检测到 bbox 为 [0,1] 范围: %s", bbox)

    # clamp 到 [0, 1]
    x1_n = max(0.0, min(1.0, x1_n))
    y1_n = max(0.0, min(1.0, y1_n))
    x2_n = max(0.0, min(1.0, x2_n))
    y2_n = max(0.0, min(1.0, y2_n))

    # 归一化坐标 → 像素坐标
    x1 = max(0, int(x1_n * w) - padding)
    y1 = max(0, int(y1_n * h) - padding)
    x2 = min(w, int(x2_n * w) + padding)
    y2 = min(h, int(y2_n * h) + padding)

    # 二次校验裁剪区域
    if x2 <= x1 or y2 <= y1:
        raise ValueError(
            f"裁剪区域无效: 原图{w}x{h}, bbox={bbox}, 像素=({x1},{y1},{x2},{y2})"
        )

    logger.info(
        "裁剪配图: 原图 %dx%d, 归一化=(%.4f,%.4f,%.4f,%.4f), 像素区域=(%d,%d,%d,%d), 尺寸=%dx%d",
        w, h, x1_n, y1_n, x2_n, y2_n, x1, y1, x2, y2, x2 - x1, y2 - y1,
    )

    # 警告：如果原图分辨率超出推荐范围，提示定位可能不精准
    if w > RECOMMEND_MAX or h > RECOMMEND_MAX:
        logger.warning(
            "原图尺寸 %dx%d 超过 Qwen-VL 推荐范围(%d~%d)，bbox 定位可能不精准",
            w, h, RECOMMEND_MIN, RECOMMEND_MAX,
        )

    cropped = img.crop((x1, y1, x2, y2))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(output_path, "PNG")
    return output_path
