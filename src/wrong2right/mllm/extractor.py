"""多模态大模型提取器：发送图片 + 结构化 Prompt，解析返回 JSON。"""

from __future__ import annotations

import base64
import json
import logging
import re
from pathlib import Path

from openai import OpenAI
from PIL import Image

from ..config import AppConfig
from ..core.models import ExtractionResult, ExtractionResponse, Subject
from .prompt import SYSTEM_PROMPT, USER_PROMPT

logger = logging.getLogger("wrong2right.mllm")


def _image_to_data_url(image_path: Path) -> str:
    """将本地图片转为 data URL（base64），供多模态接口使用。"""
    img = Image.open(image_path)
    fmt = (img.format or "PNG").upper()
    mime = "jpeg" if fmt in ("JPG", "JPEG") else fmt.lower()
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/{mime};base64,{b64}"


def _strip_think(text: str) -> str:
    """剥离 Qwen3 thinking 模式产生的 <think>...</think> 内容（防御性）。"""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)


def _extract_json(text: str) -> dict:
    """容错地从模型返回文本中提取 JSON。

    处理顺序：剥离 think 标签 → 去 markdown 代码块 → 直接解析 → 正则兜底。
    """
    text = _strip_think(text).strip()
    # 去除可能的 ```json ... ``` 包裹
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        text = match.group(1)
    # 直接尝试解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 退一步：抓取第一个 {...}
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

        一张图片可能含多道题，仅返回有错误标记的错题。
        """
        logger.info("开始识别图片: %s", image_path)
        data_url = _image_to_data_url(Path(image_path))
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": USER_PROMPT},
                        {"type": "image_url", "image_url": {"url": data_url}},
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

        # 兼容两种返回格式：{"problems": [...]} 或直接 {...}(单题)
        if "problems" in data:
            problems_data = data["problems"]
        else:
            # 旧格式单题兜底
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
