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
    color: #d8d8e8;
    background: transparent;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
}
QMainWindow, QDialog {
    background: #1a1a2e;
}
QLabel {
    color: #d8d8e8;
    background: transparent;
}
/* 标题类标签用 NVIDIA 绿 */
QLabel#sectionTitle {
    color: #76b900;
    font-size: 14px;
    font-weight: bold;
    padding: 2px 0;
}
QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTimeEdit,
QLineEdit, QPlainTextEdit, QTextEdit {
    color: #d8d8e8;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: #76b900;
    selection-color: #1a1a2e;
}
QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus,
QDateEdit:focus, QDateTimeEdit:focus, QSpinBox:focus {
    border: 1px solid #76b900;
}
QComboBox QAbstractItemView {
    color: #d8d8e8;
    background: #16213e;
    selection-background-color: #76b900;
    selection-color: #1a1a2e;
    border: 1px solid #2a3a5e;
    border-radius: 6px;
    padding: 4px;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid #76b900;
    margin-right: 8px;
}
QPushButton {
    color: #1a1a2e;
    background: #76b900;
    border: none;
    border-radius: 6px;
    padding: 7px 18px;
    font-weight: bold;
    font-size: 13px;
}
QPushButton:hover {
    background: #8fd400;
}
QPushButton:pressed {
    background: #5a8f00;
}
QPushButton:disabled {
    background: #2a2a3e;
    color: #555;
}
/* 次要按钮（灰色调） */
QPushButton#secondary {
    background: #2a3a5e;
    color: #d8d8e8;
}
QPushButton#secondary:hover {
    background: #3a4a6e;
}
/* 危险按钮（删除等） */
QPushButton#danger {
    background: #8b2020;
    color: #fff;
}
QPushButton#danger:hover {
    background: #a52a2a;
}
QCheckBox {
    color: #d8d8e8;
    background: transparent;
    spacing: 6px;
    padding: 2px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #2a3a5e;
    border-radius: 4px;
    background: #16213e;
}
QCheckBox::indicator:checked {
    background: #76b900;
    border-color: #76b900;
}
QListWidget {
    color: #d8d8e8;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 6px;
    outline: none;
    padding: 2px;
}
QListWidget::item {
    padding: 4px 6px;
    border-radius: 4px;
}
QListWidget::item:selected {
    background: #2a3a5e;
    color: #76b900;
}
QListWidget::item:hover {
    background: #1e2a4a;
}
QTreeWidget {
    color: #d8d8e8;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 6px;
    padding: 2px;
}
QTreeWidget::item:selected {
    background: #2a3a5e;
    color: #76b900;
}
QTabWidget::pane {
    border: 1px solid #2a3a5e;
    background: #1a1a2e;
    border-radius: 6px;
    margin-top: -1px;
}
QTabBar::tab {
    color: #8088a0;
    background: #141426;
    border: 1px solid #2a3a5e;
    border-bottom: none;
    padding: 10px 28px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 3px;
    font-size: 14px;
}
QTabBar::tab:selected {
    color: #76b900;
    background: #1a1a2e;
    border-bottom: 3px solid #76b900;
    font-weight: bold;
}
QTabBar::tab:hover:!selected {
    color: #b0b8d0;
    background: #1e2a4a;
}
QProgressBar {
    color: #d8d8e8;
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 6px;
    text-align: center;
    font-weight: bold;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #5a8f00, stop:1 #76b900);
    border-radius: 5px;
}
QStatusBar {
    color: #8088a0;
    background: #0f0f1e;
    border-top: 1px solid #2a3a5e;
    padding: 2px 8px;
}
QStatusBar::item {
    border: none;
}
QSplitter::handle {
    background: #1e1e34;
}
QSplitter::handle:hover {
    background: #76b900;
}
QGroupBox {
    border: 1px solid #2a3a5e;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 12px;
    color: #76b900;
    font-weight: bold;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QScrollBar:vertical {
    background: #141426;
    width: 12px;
    border: none;
    border-radius: 6px;
}
QScrollBar::handle:vertical {
    background: #2a3a5e;
    border-radius: 6px;
    min-height: 40px;
}
QScrollBar::handle:vertical:hover {
    background: #76b900;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #141426;
    height: 12px;
    border: none;
    border-radius: 6px;
}
QScrollBar::handle:horizontal {
    background: #2a3a5e;
    border-radius: 6px;
    min-width: 40px;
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
    padding: 6px 10px;
    border-radius: 4px;
    font-weight: bold;
}
QMenuBar {
    background: #0f0f1e;
    color: #d8d8e8;
    border-bottom: 1px solid #2a3a5e;
    padding: 2px;
}
QMenuBar::item:selected {
    background: #2a3a5e;
    border-radius: 4px;
}
QMenu {
    background: #16213e;
    color: #d8d8e8;
    border: 1px solid #2a3a5e;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 24px;
    border-radius: 4px;
}
QMenu::item:selected {
    background: #76b900;
    color: #1a1a2e;
}
QFrame#card {
    background: #16213e;
    border: 1px solid #2a3a5e;
    border-radius: 8px;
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
