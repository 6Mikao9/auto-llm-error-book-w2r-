"""多模态大模型提取器：发送图片 + 结构化 Prompt，解析返回 JSON。

图像预处理严格遵循 Qwen3.7-Plus 原生规范：
1. 非等比 LANCZOS 正方形拉伸（消除 Y 轴漂移）
2. 32 像素网格对齐（ViT patch 对齐）
3. 接口级像素锁定（min_pixels = max_pixels，防止服务端下采样）
"""

from __future__ import annotations

import base64
import io
import json
import logging
import re
from pathlib import Path

from openai import OpenAI
from PIL import Image

from ..config import AppConfig
from ..core.models import ExtractionResult, Subject
from .prompt import SYSTEM_PROMPT, USER_PROMPT

logger = logging.getLogger("wrong2right.mllm")

# Qwen3.7-Plus ViT patch 对齐基数（16x16 patch + 2x spatial merge = 32）
PATCH_ALIGN = 32
# Qwen3.7-Plus 推荐分辨率范围
RES_MIN = 480
RES_MAX = 2560


def _align_to_32(n: int) -> int:
    """向上对齐到 32 的倍数（ViT patch 网格对齐）。"""
    return ((n + PATCH_ALIGN - 1) // PATCH_ALIGN) * PATCH_ALIGN


def _preprocess_image(image_path: Path) -> tuple[bytes, str, int, int]:
    """Qwen3.7-Plus 原生图像预处理。

    步骤：
    1. 读取原图
    2. 取长边，缩放到 [480, 2560] 范围内
    3. 向上对齐到 32 的倍数（ViT patch 对齐）
    4. LANCZOS 非等比拉伸为正方形（消除 Y 轴漂移）
    5. 转 PNG bytes

    Returns:
        (png_bytes, mime_type, square_size, original_size)
        square_size: 正方形边长
        original_size: (orig_w, orig_h) 原图尺寸（用于裁剪映射）
    """
    img = Image.open(image_path).convert("RGB")
    orig_w, orig_h = img.size

    # 取长边，缩放到推荐范围
    long_side = max(orig_w, orig_h)
    if long_side > RES_MAX:
        scale = RES_MAX / long_side
    elif long_side < RES_MIN:
        scale = RES_MIN / long_side
    else:
        scale = 1.0

    target = _align_to_32(int(long_side * scale))
    # 确保在范围内
    target = max(RES_MIN, min(RES_MAX, target))
    # 再次对齐
    target = _align_to_32(target)

    logger.info(
        "图像预处理: 原图 %dx%d → LANCZOS正方形拉伸 %dx%d (32对齐, 推荐范围%d~%d)",
        orig_w, orig_h, target, target, RES_MIN, RES_MAX,
    )

    # LANCZOS 非等比拉伸为正方形
    img_square = img.resize((target, target), Image.Resampling.LANCZOS)

    # 转 PNG bytes
    buf = io.BytesIO()
    img_square.save(buf, format="PNG")
    return buf.getvalue(), "image/png", target, (orig_w, orig_h)


def _image_to_content(image_path: Path) -> tuple[list, int, int]:
    """构建 OpenAI 兼容的图片 content 元素，含像素锁定。

    Returns:
        (content_element, square_size, orig_w, orig_h)
    """
    png_bytes, mime, square_size, (orig_w, orig_h) = _preprocess_image(image_path)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    data_url = f"data:{mime};base64,{b64}"

    # 像素锁定：min_pixels = max_pixels = square_size^2
    # 防止服务端自动下采样导致 bbox 漂移
    locked_pixels = square_size * square_size

    content_element = {
        "type": "image_url",
        "image_url": {"url": data_url},
        "min_pixels": locked_pixels,
        "max_pixels": locked_pixels,
    }
    return [content_element], square_size, orig_w, orig_h


def _strip_think(text: str) -> str:
    """剥离 Qwen3 thinking 模式产生的 <think>...</think> 内容（防御性）。"""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)


def _extract_json(text: str) -> dict:
    """容错地从模型返回文本中提取 JSON。"""
    text = _strip_think(text).strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        text = match.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


class MLLMExtractor:
    """多模态大模型提取器。"""

    def __init__(self, config: AppConfig):
        self.config = config
        self.client = OpenAI(api_key=config.mllm.api_key, base_url=config.mllm.base_url)
        self.model = config.mllm.model

    def extract_all(self, image_path: Path) -> list[ExtractionResult]:
        """对一张错题图片进行结构化提取，返回所有错题列表（可能为空）。

        图像预处理遵循 Qwen3.7-Plus 原生规范：
        - LANCZOS 正方形拉伸（消除 Y 轴漂移）
        - 32 像素网格对齐（ViT patch 对齐）
        - 接口级像素锁定（min_pixels = max_pixels）
        """
        logger.info("开始识别图片: %s", image_path)

        # 原生图像预处理 + 像素锁定
        image_content, square_size, orig_w, orig_h = _image_to_content(Path(image_path))
        logger.info(
            "发送给模型: %dx%d 正方形(32对齐), 像素锁定=%d, 原图=%dx%d",
            square_size, square_size, square_size * square_size, orig_w, orig_h,
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": USER_PROMPT},
                        *image_content,
                    ],
                },
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            extra_body={"enable_thinking": False},
            max_tokens=8192,
        )
        content = response.choices[0].message.content or ""
        logger.debug("模型原始返回: %s", content[:800])
        data = _extract_json(content)

        if "problems" in data:
            problems_data = data["problems"]
        else:
            problems_data = [data] if data.get("subject") else []

        results: list[ExtractionResult] = []
        for item in problems_data:
            item["subject"] = Subject.from_str(item.get("subject", "其他"))
            try:
                results.append(ExtractionResult.model_validate(item))
            except Exception as e:  # noqa: BLE001
                logger.warning("解析某道错题失败，跳过: %s", e)

        logger.info(
            "识别完成: 共 %d 道错题 %s",
            len(results),
            [(r.subject.value, r.sub_subject) for r in results],
        )
        return results
