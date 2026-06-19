"""右栏 PDF 预览面板。"""

from __future__ import annotations

import logging

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

logger = logging.getLogger("wrong2right.gui")


class PdfPreviewPanel(QWidget):
    """PDF 预览：编译后展示当前错题/错题本 PDF。"""

    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("PDF 预览"))
        toolbar.addStretch()
        layout.addLayout(toolbar)

        self.view = QPdfView()
        self.document = QPdfDocument(self)
        self.view.setDocument(self.document)
        layout.addWidget(self.view, stretch=1)

        self.status = QLabel("尚未生成 PDF")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setStyleSheet("color:#888; padding:8px;")

    def load_pdf(self, pdf_path: str) -> bool:
        """加载 PDF 文件（带异常保护）。返回是否成功。"""
        try:
            return self._do_load(pdf_path)
        except Exception as e:  # noqa: BLE001
            logger.warning("PDF预览加载异常: %s", e, exc_info=True)
            self.status.setText(f"预览出错: {e}")
            return False

    def _do_load(self, pdf_path: str) -> bool:
        p = Path(pdf_path)
        if not p.exists():
            self.status.setText(f"PDF 不存在: {pdf_path}")
            return False
        # QPdfDocument.load 需要 str 类型，不能传 Path
        status = self.document.load(str(p))
        if status == QPdfDocument.Status.Ready:
            self.view.setPageMode(QPdfView.PageMode.MultiPage)
            return True
        self.status.setText(f"PDF 加载失败 (status={status})")
        return False
