"""图像裁剪：按 Qwen3.7-Plus 原生 0-1000 归一化 bbox 裁剪配图。

严格遵循 Qwen3-VL / Qwen3.7-Plus 的坐标逆映射规范：
    x_px = round(x / 1000 * (W - 1))
    y_px = round(y / 1000 * (H - 1))

参考：Qwen3.7-Plus 与 Qwen3-VL 多模态空间感知与边界框输出规则深度研究报告
"""

from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image

logger = logging.getLogger("wrong2right.image")

# Qwen3.7-Plus 原生归一化坐标上界
NORMALIZED_MAX = 1000


def _to_pixel(coord_norm: float, dim_size: int) -> int:
    """Qwen3.7-Plus 原生坐标逆映射：归一化坐标 → 像素坐标。

    公式: px = round(coord / 1000 * (dim_size - 1))
    """
    return round(coord_norm / NORMALIZED_MAX * (dim_size - 1))


def crop_figure(
    image_path: Path,
    bbox: list[float],
    output_path: Path,
    expand_ratio: float = 0.2,
) -> Path:
    """按 Qwen3.7-Plus 原生 0-1000 归一化 bbox 从原图裁剪配图并保存为 PNG。

    使用官方逆映射公式: x_px = round(x/1000 * (W-1))
    裁剪区域按 expand_ratio 比例向四周扩大，确保把整张配图完整塞进去。

    Args:
        image_path: 原图路径
        bbox: [x1, y1, x2, y2]，归一化到 [0, 1000]
        output_path: 裁剪图保存路径
        expand_ratio: 向四周扩大的比例(0.2=扩大20%)，确保完整包含配图

    Returns:
        保存后的配图路径

    Raises:
        ValueError: bbox 无效时
    """
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    # 校验 bbox
    if not bbox or len(bbox) != 4:
        raise ValueError(f"bbox 格式无效: {bbox}，应为 [x1,y1,x2,y2]")
    x1_n, y1_n, x2_n, y2_n = [float(v) for v in bbox]
    if x2_n <= x1_n or y2_n <= y1_n:
        raise ValueError(f"bbox 坐标无效(宽高<=0): {bbox}")

    # clamp 到 [0, 1000]
    x1_n = max(0.0, min(float(NORMALIZED_MAX), x1_n))
    y1_n = max(0.0, min(float(NORMALIZED_MAX), y1_n))
    x2_n = max(0.0, min(float(NORMALIZED_MAX), x2_n))
    y2_n = max(0.0, min(float(NORMALIZED_MAX), y2_n))

    # Qwen3.7-Plus 原生逆映射公式
    px_x1 = _to_pixel(x1_n, w)
    px_y1 = _to_pixel(y1_n, h)
    px_x2 = _to_pixel(x2_n, w)
    px_y2 = _to_pixel(y2_n, h)

    # 按比例向四周扩大裁剪区域（确保完整包含配图）
    box_w = px_x2 - px_x1
    box_h = px_y2 - px_y1
    expand_x = int(box_w * expand_ratio)
    expand_y = int(box_h * expand_ratio)
    # 至少扩大 10 像素
    expand_x = max(expand_x, 10)
    expand_y = max(expand_y, 10)

    x1 = max(0, px_x1 - expand_x)
    y1 = max(0, px_y1 - expand_y)
    x2 = min(w, px_x2 + expand_x)
    y2 = min(h, px_y2 + expand_y)

    if x2 <= x1 or y2 <= y1:
        raise ValueError(
            f"裁剪区域无效: 原图{w}x{h}, bbox={bbox}, 像素=({x1},{y1},{x2},{y2})"
        )

    logger.info(
        "裁剪配图(Qwen原生+扩大%.0f%%): 原图 %dx%d, bbox=[%.0f,%.0f,%.0f,%.0f]/1000, "
        "原始框=%dx%d, 扩大=%d/%d像素, 最终=(%d,%d,%d,%d) %dx%d",
        expand_ratio * 100, w, h, x1_n, y1_n, x2_n, y2_n,
        box_w, box_h, expand_x, expand_y, x1, y1, x2, y2, x2 - x1, y2 - y1,
    )

    cropped = img.crop((x1, y1, x2, y2))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(output_path, "PNG")
    return output_path
