"""GUI 应用入口：python -m wrong2right.gui.app"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ..config import load_config
from .main_window import MainWindow


def main() -> int:
    try:
        config = load_config()
    except RuntimeError as e:
        print(f"配置错误: {e}", file=sys.stderr)
        return 2

    app = QApplication(sys.argv)
    app.setApplicationName("AI 错题整理助手")
    window = MainWindow(config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
