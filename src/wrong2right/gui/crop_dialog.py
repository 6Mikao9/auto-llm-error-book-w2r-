"""交互式配图裁剪对话框：在原图上鼠标拖拽选区裁剪。"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from PySide6.QtCore import Qt, QPoint, QRect, QSize
from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QMouseEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

logger = logging.getLogger("wrong2right.gui")

# 预览图最大显示尺寸
_DISPLAY_MAX = 800


class CropCanvas(QLabel):
    """可拖拽选区的图片画布。"""

    def __init__(self, pixmap: QPixmap):
        super().__init__()
        self._original = pixmap
        # 缩放到合适显示尺寸
        scaled = pixmap.scaled(
            _DISPLAY_MAX, _DISPLAY_MAX,
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        self.setPixmap(scaled)
        self._display_size = scaled.size()
        self._scale = pixmap.width() / scaled.width()
        self._start = QPoint()
        self._end = QPoint()
        self._selecting = False
        self.setMouseTracking(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(scaled.size())

    @property
    def scale(self) -> float:
        return self._scale

    @property
    def display_size(self) -> QSize:
        return self._display_size

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._start = event.position().toPoint()
            self._end = self._start
            self._selecting = True

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._selecting:
            self._end = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._selecting = False
            self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._start.isNull() and not self._end.isNull():
            painter = QPainter(self)
            # 半透明遮罩
            rect = QRect(self._start, self._end).normalized()
            if rect.width() < 5 or rect.height() < 5:
                return
            # 画选区边框（NVIDIA绿）
            pen = QPen(QColor("#76b900"), 2)
            painter.setPen(pen)
            painter.drawRect(rect)
            # 四角标识
            painter.setBrush(QColor("#76b900"))
            for corner in [rect.topLeft(), rect.topRight(),
                           rect.bottomLeft(), rect.bottomRight()]:
                painter.drawRect(corner.x() - 3, corner.y() - 3, 6, 6)

    def get_selection_rect(self) -> QRect | None:
        """返回选区矩形（显示坐标），无有效选区返回 None。"""
        if self._start.isNull() or self._end.isNull():
            return None
        rect = QRect(self._start, self._end).normalized()
        if rect.width() < 10 or rect.height() < 10:
            return None
        return rect

    def get_original_crop_rect(self) -> tuple[int, int, int, int] | None:
        """返回原图坐标系的裁剪区域 (x1, y1, x2, y2)，无选区返回 None。"""
        rect = self.get_selection_rect()
        if rect is None:
            return None
        # 标签内可能有对齐偏移，计算 pixmap 实际左上角
        pm = self.pixmap()
        if pm is None:
            return None
        # QLabel 居中对齐时的偏移
        offset_x = (self.width() - pm.width()) // 2
        offset_y = (self.height() - pm.height()) // 2
        x1 = int((rect.x() - offset_x) * self._scale)
        y1 = int((rect.y() - offset_y) * self._scale)
        x2 = int((rect.x() + rect.width() - offset_x) * self._scale)
        y2 = int((rect.y() + rect.height() - offset_y) * self._scale)
        # clamp
        ow = self._original.width()
        oh = self._original.height()
        x1 = max(0, min(ow, x1))
        y1 = max(0, min(oh, y1))
        x2 = max(0, min(ow, x2))
        y2 = max(0, min(oh, y2))
        if x2 <= x1 or y2 <= y1:
            return None
        return (x1, y1, x2, y2)


class CropDialog(QDialog):
    """配图裁剪对话框：在原图上拖拽选区，确认后裁剪保存。"""

    def __init__(self, image_path: str, output_dir: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("手动裁剪配图")
        self.resize(880, 700)
        self._image_path = image_path
        self._output_dir = output_dir
        self._output_path: str | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # 提示
        hint = QLabel("在原图上拖拽鼠标框选配图区域，然后点击「裁剪保存」")
        hint.setStyleSheet("color: #76b900; font-size: 14px; padding: 8px;")
        hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint)

        # 画布
        pixmap = QPixmap(self._image_path)
        if pixmap.isNull():
            layout.addWidget(QLabel("无法加载原图"))
            return
        self.canvas = CropCanvas(pixmap)
        layout.addWidget(self.canvas, stretch=1)

        # 按钮
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_clear = QPushButton("清除选区")
        self.btn_clear.clicked.connect(self._clear_selection)
        btn_row.addWidget(self.btn_clear)

        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_crop = QPushButton("✂ 裁剪保存")
        self.btn_crop.clicked.connect(self._on_crop)
        btn_row.addWidget(self.btn_crop)
        layout.addLayout(btn_row)

    def _clear_selection(self) -> None:
        self.canvas._start = QPoint()
        self.canvas._end = QPoint()
        self.canvas.update()

    def _on_crop(self) -> None:
        rect = self.canvas.get_original_crop_rect()
        if rect is None:
            return
        x1, y1, x2, y2 = rect
        from PIL import Image

        img = Image.open(self._image_path).convert("RGB")
        cropped = img.crop((x1, y1, x2, y2))

        self._output_dir.mkdir(parents=True, exist_ok=True)
        fig_name = f"fig_manual_{uuid.uuid4().hex[:8]}.png"
        out_path = self._output_dir / fig_name
        cropped.save(str(out_path), "PNG")
        self._output_path = str(out_path)

        logger.info("手动裁剪配图: 原图区域=(%d,%d,%d,%d) → %s", x1, y1, x2, y2, out_path.name)
        self.accept()

    def get_output_path(self) -> str | None:
        return self._output_path
