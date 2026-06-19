"""配置加载：API Key 走 .env，其余偏好走 config.json。"""

from __future__ import annotations

import json
import os
from pathlib import Path

from pydantic import BaseModel
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class MLLMConfig(BaseModel):
    api_key: str
    base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    model: str = "qwen-vl-max"


class LatexConfig(BaseModel):
    engine: str = "xelatex"


class AppConfig(BaseModel):
    mllm: MLLMConfig
    latex: LatexConfig = LatexConfig()
    data_dir: Path = Path("data")


def load_config(config_path: Path | None = None) -> AppConfig:
    """加载配置：.env 提供 API Key，config.json 提供其余偏好。"""
    load_dotenv(PROJECT_ROOT / ".env")

    cfg_path = config_path or (PROJECT_ROOT / "config.json")
    raw: dict = {}
    if cfg_path.exists():
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))

    api_key = os.getenv("MLLM_API_KEY", "") or raw.get("mllm", {}).get("api_key", "")
    if not api_key:
        raise RuntimeError(
            "未找到 MLLM API Key。请在项目根目录创建 .env 并设置 MLLM_API_KEY "
            "（可参考 .env.example）。"
        )

    mllm_raw = {**raw.get("mllm", {}), "api_key": api_key}
    return AppConfig(
        mllm=MLLMConfig(**mllm_raw),
        latex=LatexConfig(**raw.get("latex", {})),
        data_dir=Path(raw.get("data_dir", "data")),
    )
