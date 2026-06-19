"""运行日志配置：写入文件 + 控制台，便于 debug。"""

from __future__ import annotations

import logging
from pathlib import Path

_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_configured = False


def setup_logging(log_dir: str | Path = "data/logs", level: int = logging.DEBUG) -> Path:
    """配置全局日志。返回日志文件路径。

    - 控制台输出 INFO 及以上
    - 文件记录 DEBUG 及以上（含详细调试信息）
    """
    global _configured
    if _configured:
        return _get_log_file(log_dir)

    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.log"

    root = logging.getLogger()
    root.setLevel(level)

    # 避免重复添加 handler
    if not root.handlers:
        # 文件 handler（详细）
        fh = logging.FileHandler(str(log_file), encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter(_LOG_FORMAT, _DATE_FORMAT))
        root.addHandler(fh)

        # 控制台 handler（精简）
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        root.addHandler(ch)

    _configured = True
    return log_file


def _get_log_file(log_dir: str | Path) -> Path:
    return Path(log_dir) / "app.log"
