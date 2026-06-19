"""图像裁剪：按归一化 bbox 裁剪配图。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

# 大模型输出的 bbox 归一化区间上界
NORMALIZED_MAX = 1000


def crop_figure(
    image_path: Path,
    bbox: list[float],
    output_path: Path,
    padding: int = 8,
) -> Path:
    """按归一化坐标 [0,1000] 的 bbox 从原图裁剪配图并保存为 PNG。

    Args:
        image_path: 原图路径
        bbox: [x1, y1, x2, y2]，归一化到 [0,1000]
        output_path: 裁剪图保存路径
        padding: 四周留白像素，避免裁太紧

    Returns:
        保存后的配图路径
    """
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    x1 = max(0, int(bbox[0] / NORMALIZED_MAX * w) - padding)
    y1 = max(0, int(bbox[1] / NORMALIZED_MAX * h) - padding)
    x2 = min(w, int(bbox[2] / NORMALIZED_MAX * w) + padding)
    y2 = min(h, int(bbox[3] / NORMALIZED_MAX * h) + padding)

    cropped = img.crop((x1, y1, x2, y2))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cropped.save(output_path, "PNG")
    return output_path
