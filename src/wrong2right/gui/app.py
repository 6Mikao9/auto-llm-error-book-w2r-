"""GUI 应用入口：python -m wrong2right.gui.app"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from ..config import load_config
from ..logging_config import setup_logging
from .main_window import MainWindow

# 全局样式表：强制深色文字 + 浅色背景，解决 Windows 暗色主题下文字看不清
_GLOBAL_QSS = """
QWidget {
    color: #222222;
    background: transparent;
}
QMainWindow, QDialog {
    background: #ffffff;
}
QLabel {
    color: #222222;
    background: transparent;
}
QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTimeEdit,
QLineEdit, QPlainTextEdit, QTextEdit {
    color: #222222;
    background: #ffffff;
    border: 1px solid #c0c0c0;
    border-radius: 3px;
    padding: 2px 4px;
}
QComboBox QAbstractItemView {
    color: #222222;
    background: #ffffff;
    selection-background-color: #4a90d9;
    selection-color: #ffffff;
}
QPushButton {
    color: #222222;
    background: #f0f0f0;
    border: 1px solid #c0c0c0;
    border-radius: 3px;
    padding: 4px 12px;
}
QPushButton:hover {
    background: #e0e8f0;
    border-color: #4a90d9;
}
QPushButton:pressed {
    background: #d0d8e0;
}
QCheckBox {
    color: #222222;
    background: transparent;
}
QListWidget {
    color: #222222;
    background: #ffffff;
    border: 1px solid #d0d0d0;
}
QTreeWidget {
    color: #222222;
    background: #ffffff;
    border: 1px solid #d0d0d0;
}
QTabWidget::pane {
    border: 1px solid #d0d0d0;
    background: #ffffff;
}
QTabBar::tab {
    color: #444444;
    background: #f5f5f5;
    border: 1px solid #d0d0d0;
    padding: 6px 16px;
}
QTabBar::tab:selected {
    color: #222222;
    background: #ffffff;
    border-bottom: none;
}
QProgressBar {
    color: #222222;
    background: #f0f0f0;
    border: 1px solid #c0c0c0;
    border-radius: 3px;
    text-align: center;
}
QProgressBar::chunk {
    background: #4a90d9;
}
QStatusBar {
    color: #555555;
    background: #f5f5f5;
}
QSplitter::handle {
    background: #e0e0e0;
}
QScrollBar:vertical {
    background: #f5f5f5;
}
QScrollBar:horizontal {
    background: #f5f5f5;
}
"""


def main() -> int:
    try:
        config = load_config()
    except RuntimeError as e:
        print(f"配置错误: {e}", file=sys.stderr)
        return 2

    # 初始化运行日志
    log_file = setup_logging(Path.cwd() / config.data_dir / "logs")
    import logging
    logging.getLogger("wrong2right").info("===== GUI 启动，日志文件: %s =====", log_file)

    app = QApplication(sys.argv)
    app.setApplicationName("AI 错题整理助手")
    app.setStyleSheet(_GLOBAL_QSS)
    window = MainWindow(config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
