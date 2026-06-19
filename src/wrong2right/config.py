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


class ImageConfig(BaseModel):
    """图像预处理策略配置。

    模式说明：
    - "default": 不预处理，直接发送原图，服务端自动下采样。
                 成本最低（图片Token少），但bbox可能因服务端缩放而漂移。
    - "square": LANCZOS正方形拉伸 + 32像素对齐 + 像素锁定。
                 bbox精度最高，但图片Token消耗约4倍。
    - "square_lite": 正方形拉伸但限制到较小分辨率(1280)，精度与成本折中。
    """
    mode: str = "default"  # default / square / square_lite
    # square 模式最大分辨率
    square_max: int = 2560
    # square_lite 模式最大分辨率
    square_lite_max: int = 1280


class AppConfig(BaseModel):
    mllm: MLLMConfig
    latex: LatexConfig = LatexConfig()
    image: ImageConfig = ImageConfig()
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
        image=ImageConfig(**raw.get("image", {})),
        data_dir=Path(raw.get("data_dir", "data")),
    )
