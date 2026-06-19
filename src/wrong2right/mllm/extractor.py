"""多模态大模型提取器：发送图片 + 结构化 Prompt，解析返回 JSON。

图像预处理策略可配置（config.json → image.mode）：
- "default": 不预处理，直接发送原图（成本最低，bbox可能漂移）
- "square": LANCZOS正方形拉伸+32对齐+像素锁定（精度最高，Token约4倍）
- "square_lite": 正方形拉伸限制到1280（精度与成本折中）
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

from ..config import AppConfig, ImageConfig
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


def _preprocess_default(image_path: Path) -> tuple[bytes, str]:
    """默认模式：直接发送原图，不做预处理。"""
    img = Image.open(image_path).convert("RGB")
    orig_format = (img.format or "PNG").upper()
    mime = "jpeg" if orig_format in ("JPG", "JPEG") else "png"
    fmt = "JPEG" if orig_format in ("JPG", "JPEG") else "PNG"
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    logger.info("图像预处理[default]: 原图 %dx%d，直接发送", img.size[0], img.size[1])
    return buf.getvalue(), f"image/{mime}"


def _preprocess_square(image_path: Path, max_res: int) -> tuple[bytes, str, int]:
    """正方形拉伸模式：LANCZOS + 32对齐 + 像素锁定。

    Returns:
        (png_bytes, mime, square_size)
    """
    img = Image.open(image_path).convert("RGB")
    orig_w, orig_h = img.size

    long_side = max(orig_w, orig_h)
    if long_side > max_res:
        scale = max_res / long_side
    elif long_side < RES_MIN:
        scale = RES_MIN / long_side
    else:
        scale = 1.0

    target = _align_to_32(int(long_side * scale))
    target = max(RES_MIN, min(max_res, target))
    target = _align_to_32(target)

    logger.info(
        "图像预处理[square max=%d]: 原图 %dx%d → LANCZOS正方形 %dx%d (32对齐)",
        max_res, orig_w, orig_h, target, target,
    )

    img_square = img.resize((target, target), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img_square.save(buf, format="PNG")
    return buf.getvalue(), "image/png", target


def _image_to_content(image_path: Path, img_cfg: ImageConfig) -> list:
    """根据配置构建图片 content 元素。

    Returns:
        content 元素列表（单元素列表）
    """
    mode = img_cfg.mode

    if mode == "square":
        png_bytes, mime, square_size = _preprocess_square(image_path, img_cfg.square_max)
        locked_pixels = square_size * square_size
        b64 = base64.b64encode(png_bytes).decode("ascii")
        return [{
            "type": "image_url",
            "image_url": {"url": f"data:{mime};base64,{b64}"},
            "min_pixels": locked_pixels,
            "max_pixels": locked_pixels,
        }]

    elif mode == "square_lite":
        png_bytes, mime, square_size = _preprocess_square(image_path, img_cfg.square_lite_max)
        locked_pixels = square_size * square_size
        b64 = base64.b64encode(png_bytes).decode("ascii")
        return [{
            "type": "image_url",
            "image_url": {"url": f"data:{mime};base64,{b64}"},
            "min_pixels": locked_pixels,
            "max_pixels": locked_pixels,
        }]

    else:  # default
        img_bytes, mime = _preprocess_default(image_path)
        b64 = base64.b64encode(img_bytes).decode("ascii")
        return [{
            "type": "image_url",
            "image_url": {"url": f"data:{mime};base64,{b64}"},
        }]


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
        self.img_cfg = config.image

    def extract_all(self, image_path: Path) -> list[ExtractionResult]:
        """对一张错题图片进行结构化提取，返回所有错题列表（可能为空）。"""
        logger.info("开始识别图片: %s (预处理模式: %s)", image_path, self.img_cfg.mode)

        image_content = _image_to_content(Path(image_path), self.img_cfg)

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
