"""GUI 应用入口：python -m wrong2right.gui.app"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from ..config import load_config
from ..logging_config import setup_logging
from .main_window import MainWindow

# 英伟达 (NVIDIA) 配色主题
# 深色背景 + NVIDIA 绿(#76b900)强调色
_GLOBAL_QSS = """
QWidget {
    color: #e0e0e0;
    background: transparent;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
}
QMainWindow, QDialog {
    background: #1a1a2e;
}
QLabel {
    color: #e0e0e0;
    background: transparent;
}
QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTimeEdit,
QLineEdit, QPlainTextEdit, QTextEdit {
    color: #e0e0e0;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 4px;
    padding: 3px 6px;
    selection-background-color: #76b900;
    selection-color: #1a1a2e;
}
QComboBox QAbstractItemView {
    color: #e0e0e0;
    background: #16213e;
    selection-background-color: #76b900;
    selection-color: #1a1a2e;
    border: 1px solid #2a3a5e;
}
QComboBox::drop-down {
    border: none;
}
QPushButton {
    color: #1a1a2e;
    background: #76b900;
    border: none;
    border-radius: 4px;
    padding: 6px 16px;
    font-weight: bold;
}
QPushButton:hover {
    background: #8fd400;
}
QPushButton:pressed {
    background: #5a8f00;
}
QPushButton:disabled {
    background: #3a3a4e;
    color: #666;
}
QCheckBox {
    color: #e0e0e0;
    background: transparent;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #2a3a5e;
    border-radius: 3px;
    background: #16213e;
}
QCheckBox::indicator:checked {
    background: #76b900;
    border-color: #76b900;
}
QListWidget {
    color: #e0e0e0;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 4px;
    outline: none;
}
QListWidget::item:selected {
    background: #2a3a5e;
    color: #76b900;
}
QListWidget::item:hover {
    background: #1e2a4a;
}
QTreeWidget {
    color: #e0e0e0;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 4px;
}
QTreeWidget::item:selected {
    background: #2a3a5e;
    color: #76b900;
}
QTabWidget::pane {
    border: 1px solid #2a3a5e;
    background: #1a1a2e;
    border-radius: 4px;
}
QTabBar::tab {
    color: #888;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-bottom: none;
    padding: 8px 20px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    color: #76b900;
    background: #1a1a2e;
    border-bottom: 2px solid #76b900;
}
QTabBar::tab:hover:!selected {
    color: #aaa;
    background: #1e2a4a;
}
QProgressBar {
    color: #e0e0e0;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 4px;
    text-align: center;
}
QProgressBar::chunk {
    background: #76b900;
    border-radius: 3px;
}
QStatusBar {
    color: #888;
    background: #0f0f1e;
    border-top: 1px solid #2a3a5e;
}
QStatusBar::item {
    border: none;
}
QSplitter::handle {
    background: #2a3a5e;
}
QSplitter::handle:hover {
    background: #76b900;
}
QScrollBar:vertical {
    background: #16213e;
    width: 10px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #2a3a5e;
    border-radius: 5px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #76b900;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #16213e;
    height: 10px;
    border: none;
}
QScrollBar::handle:horizontal {
    background: #2a3a5e;
    border-radius: 5px;
    min-width: 30px;
}
QScrollBar::handle:horizontal:hover {
    background: #76b900;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QToolTip {
    color: #1a1a2e;
    background: #76b900;
    border: none;
    padding: 4px 8px;
}
QMenuBar {
    background: #0f0f1e;
    color: #e0e0e0;
    border-bottom: 1px solid #2a3a5e;
}
QMenuBar::item:selected {
    background: #2a3a5e;
}
QMenu {
    background: #16213e;
    color: #e0e0e0;
    border: 1px solid #2a3a5e;
}
QMenu::item:selected {
    background: #76b900;
    color: #1a1a2e;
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
