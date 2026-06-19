"""中栏工作台：原图预览 + LaTeX 编辑器 + 科目/标签编辑 + 保存。"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core.models import Problem, Subject

logger = logging.getLogger("wrong2right.gui")

# 原图预览最大宽度（像素），防止大图撑爆内存
_PREVIEW_MAX_WIDTH = 480


class Workbench(QWidget):
    """错题编辑工作台。"""

    save_requested = Signal(str, str, str, list)   # id, latex, subject_value, tags

    def __init__(self):
        super().__init__()
        self._current: Problem | None = None
        self._build_ui()
        self.setEnabled(False)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        # 顶部：科目 + 标签
        form = QFormLayout()
        self.subject_combo = QComboBox()
        for s in Subject:
            self.subject_combo.addItem(s.value, s)
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("多个易错点用逗号分隔")
        form.addRow("科目：", self.subject_combo)
        form.addRow("易错点：", self.tags_edit)
        outer.addLayout(form)

        # 中部：左侧原图 + 右侧 LaTeX 编辑器
        splitter = QSplitter(Qt.Horizontal)

        self.image_label = QLabel("原图预览")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumWidth(280)
        self.image_label.setStyleSheet("background:#f5f5f5; border:1px solid #ddd;")
        splitter.addWidget(self.image_label)

        self.latex_edit = QPlainTextEdit()
        self.latex_edit.setPlaceholderText("大模型识别的 LaTeX 题干将显示在此处，可手动微调…")
        f = self.latex_edit.font()
        f.setFamily("Consolas")
        f.setPointSize(11)
        self.latex_edit.setFont(f)
        splitter.addWidget(self.latex_edit)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        outer.addWidget(splitter, stretch=1)

        # 底部：保存按钮
        btn_row = QHBoxLayout()
        self.id_label = QLabel("")
        btn_row.addWidget(self.id_label)
        btn_row.addStretch()
        self.save_btn = QPushButton("保存修改")
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.save_btn)
        outer.addLayout(btn_row)

    def load_problem(self, problem: Problem) -> None:
        """载入一道错题到工作台（带异常保护）。"""
        try:
            self._do_load(problem)
        except Exception as e:  # noqa: BLE001
            logger.exception("Workbench.load_problem 失败: %s", e)
            self.latex_edit.setPlainText(
                f"[加载错误] {e}\n\nLaTeX 内容:\n{problem.latex_content}"
            )
            self.setEnabled(True)

    def _do_load(self, problem: Problem) -> None:
        """实际加载逻辑。"""
        self._current = problem
        self.setEnabled(True)
        self.id_label.setText(f"ID: {problem.id}  ({problem.created_at:%Y-%m-%d})")
        self.latex_edit.setPlainText(problem.latex_content)

        # 科目下拉
        idx = self.subject_combo.findData(problem.subject)
        if idx >= 0:
            self.subject_combo.setCurrentIndex(idx)

        # 标签
        self.tags_edit.setText("，".join(problem.tags))

        # 原图预览 — 使用 PIL 先缩小再转 QPixmap，避免内存爆炸
        self.image_label.clear()  # 清除旧的 pixmap
        img_path = problem.source_image
        if img_path and Path(img_path).exists():
            try:
                from PIL import Image

                pil_img = Image.open(img_path)
                w, h = pil_img.size
                # 如果原图太大（超过 PREVIEW_MAX_WIDTH 的 2 倍），先缩小再显示
                if w > _PREVIEW_MAX_WIDTH * 2:
                    ratio = _PREVIEW_MAX_WIDTH * 2 / w
                    new_h = int(h * ratio)
                    pil_img = pil_img.resize(
                        (_PREVIEW_MAX_WIDTH * 2, new_h), Image.Resampling.LANCZOS
                    )
                # PIL → 临时文件 → QPixmap（比直接 load 更可控）
                import tempfile

                tmp = tempfile.NamedSuffix(suffix=".png", prefix="w2r_preview_")
                pil_img.convert("RGB").save(str(tmp), "PNG")
                pixmap = QPixmap(str(tmp))
                tmp.unlink(missing_ok=True)

                if not pixmap.isNull():
                    self.image_label.setPixmap(
                        pixmap.scaledToWidth(_PREVIEW_MAX_WIDTH, Qt.SmoothTransformation)
                    )
                    return
            except ImportError:
                pass  # Pillow 不可用则 fallback 到原生方式
            except Exception:  # noqa: BLE001
                logger.debug("PIL 预处理预览图失败，回退到原生方式")

            # Fallback: 直接用 QPixmap 加载（可能慢但安全）
            pixmap = QPixmap()
            pixmap.load(img_path)
            if not pixmap.isNull():
                self.image_label.setPixmap(
                    pixmap.scaledToWidth(_PREVIEW_MAX_WIDTH, Qt.SmoothTransformation)
                )
                return

        self.image_label.setText("（无法加载原图）")

    def clear(self) -> None:
        self._current = None
        self.setEnabled(False)
        self.image_label.setText("原图预览")
        self.image_label.setPixmap(QPixmap())
        self.latex_edit.clear()
        self.tags_edit.clear()
        self.id_label.setText("")

    def _on_save(self) -> None:
        if not self._current:
            return
        subj: Subject = self.subject_combo.currentData()
        tags_raw = self.tags_edit.text().strip()
        # 兼容中英文逗号
        tags = [t.strip() for t in tags_raw.replace("，", ",").split(",") if t.strip()]
        self.save_requested.emit(
            self._current.id,
            self.latex_edit.toPlainText(),
            subj.value,
            tags,
        )
