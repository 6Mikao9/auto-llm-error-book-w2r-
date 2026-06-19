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
from ..core.models import ExtractionResult, Subject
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

    def extract(self, image_path: Path) -> ExtractionResult:
        """对单张错题图片进行结构化提取。"""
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
            # qwen3.7-plus 属 Qwen3 系列，关闭 thinking 以保证 JSON 纯净、
            # 降低延迟并避免 <think> 标签占用输出 token 预算导致截断。
            extra_body={"enable_thinking": False},
            # 防止长公式题目（含多步推导）输出被截断
            max_tokens=4096,
        )
        content = response.choices[0].message.content or ""
        logger.debug("模型原始返回: %s", content[:500])
        data = _extract_json(content)
        # 科目容错转换
        data["subject"] = Subject.from_str(data.get("subject", "其他"))
        result = ExtractionResult.model_validate(data)
        logger.info(
            "识别完成: subject=%s sub=%s tags=%s",
            result.subject.value, result.sub_subject, result.knowledge_tags,
        )
        return result
