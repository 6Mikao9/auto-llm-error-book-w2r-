"""主窗口：三页 Tab 布局（导入/错题库/导出）+ 快捷键。"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
)

from ..config import AppConfig
from ..core.storage import ProblemStore
from ..gui.pages.export_page import ExportPage
from ..gui.pages.import_page import ImportPage
from ..gui.pages.library_page import LibraryPage

logger = logging.getLogger("wrong2right.gui")


class MainWindow(QMainWindow):
    """应用主窗口（三页 Tab）。"""

    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.setWindowTitle("错题整理助手  ·  NVIDIA Edition")
        self.resize(1360, 880)

        # 数据库
        self.db_path = (Path.cwd() / config.data_dir / "wrong2right.db").resolve()
        self.store = ProblemStore(self.db_path)

        self._build_ui()
        self._refresh_status()
        self._setup_shortcuts()

    def _build_ui(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.North)

        # 页1: 导入
        self.import_page = ImportPage(self.config, self.store)
        self.import_page.problem_imported.connect(self._on_problem_imported)
        self.tabs.addTab(self.import_page, "📥 导入")

        # 页2: 错题库
        self.library_page = LibraryPage(self.store)
        self.library_page.problem_changed.connect(self._refresh_status)
        self.tabs.addTab(self.library_page, "📚 错题库")

        # 页3: 导出
        self.export_page = ExportPage(self.config, self.store)
        self.tabs.addTab(self.export_page, "📄 导出")

        self.setCentralWidget(self.tabs)
        self.setStatusBar(QStatusBar())

    def _setup_shortcuts(self) -> None:
        """全局快捷键。"""
        # Ctrl+1/2/3 切换标签页
        QShortcut(QKeySequence("Ctrl+1"), self, lambda: self.tabs.setCurrentIndex(0))
        QShortcut(QKeySequence("Ctrl+2"), self, lambda: self.tabs.setCurrentIndex(1))
        QShortcut(QKeySequence("Ctrl+3"), self, lambda: self.tabs.setCurrentIndex(2))
        # Ctrl+V 粘贴（在任何页都触发导入页的粘贴）
        QShortcut(QKeySequence("Ctrl+V"), self, self._on_global_paste)
        # F5 刷新
        QShortcut(QKeySequence("F5"), self, self._refresh_all)

    # ---------------- 事件处理 ----------------

    def _on_global_paste(self) -> None:
        """全局 Ctrl+V：切换到导入页并粘贴。"""
        self.tabs.setCurrentIndex(0)
        self.import_page._on_paste()

    def _on_problem_imported(self, problem_id: str) -> None:
        """导入成功后刷新各页并提示。"""
        self._refresh_status()
        self.library_page.refresh()
        self.export_page.refresh()
        self.statusBar().showMessage(f"新错题已入库 (id={problem_id[:8]})", 4000)

    def _refresh_all(self) -> None:
        self.library_page.refresh()
        self.export_page.refresh()
        self._refresh_status()
        self.statusBar().showMessage("已刷新", 2000)

    def _refresh_status(self) -> None:
        total = self.store.count()
        unexp = len(self.store.list_unexported())
        fav = len(self.store.list(favorite_only=True))
        self.statusBar().showMessage(
            f"共 {total} 道错题  |  未导出 {unexp}  |  收藏 {fav}  |  "
            f"Ctrl+1/2/3 切页  Ctrl+V 粘贴  F5 刷新"
        )

    def closeEvent(self, event) -> None:
        self.store.close()
        super().closeEvent(event)
