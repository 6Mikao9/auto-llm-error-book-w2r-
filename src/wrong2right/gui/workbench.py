"""中栏工作台：原图预览 + LaTeX 编辑器 + 科目/子科目/知识点/收藏/删除。"""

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

from ..core.models import Problem, Subject, sub_subjects_of

logger = logging.getLogger("wrong2right.gui")

_PREVIEW_MAX_WIDTH = 480


class Workbench(QWidget):
    """错题编辑工作台。"""

    save_requested = Signal(str, str, str, str, list)
    # id, latex, subject_value, sub_subject, knowledge_tags
    favorite_requested = Signal(str)   # id
    delete_requested = Signal(str)     # id

    def __init__(self):
        super().__init__()
        self._current: Problem | None = None
        self._build_ui()
        self.setEnabled(False)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        # 顶部：科目 + 子科目 + 知识点
        form = QFormLayout()
        self.subject_combo = QComboBox()
        for s in Subject:
            self.subject_combo.addItem(s.value, s)
        self.subject_combo.currentIndexChanged.connect(self._on_subject_changed)
        self.sub_subject_combo = QComboBox()
        self.sub_subject_combo.setEditable(True)
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("多个知识点用逗号分隔，如：二重积分,极坐标")
        form.addRow("科目：", self.subject_combo)
        form.addRow("子科目：", self.sub_subject_combo)
        form.addRow("知识点：", self.tags_edit)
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

        # 底部：ID + 收藏/删除/保存
        btn_row = QHBoxLayout()
        self.id_label = QLabel("")
        btn_row.addWidget(self.id_label)
        btn_row.addStretch()

        self.favorite_btn = QPushButton("★ 收藏")
        self.favorite_btn.setCheckable(True)
        self.favorite_btn.clicked.connect(self._on_favorite)
        btn_row.addWidget(self.favorite_btn)

        self.delete_btn = QPushButton("删除")
        self.delete_btn.setStyleSheet("color: #c00;")
        self.delete_btn.clicked.connect(self._on_delete)
        btn_row.addWidget(self.delete_btn)

        self.save_btn = QPushButton("保存修改")
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.save_btn)
        outer.addLayout(btn_row)

    def _on_subject_changed(self) -> None:
        """科目变化时刷新子科目下拉选项。"""
        subj: Subject = self.subject_combo.currentData()
        self.sub_subject_combo.clear()
        for ss in sub_subjects_of(subj):
            self.sub_subject_combo.addItem(ss)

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
        self._current = problem
        self.setEnabled(True)
        self.id_label.setText(f"ID: {problem.id}  ({problem.created_at:%Y-%m-%d})")
        self.latex_edit.setPlainText(problem.latex_content)

        # 科目下拉
        idx = self.subject_combo.findData(problem.subject)
        if idx >= 0:
            self.subject_combo.setCurrentIndex(idx)
        # 子科目（先刷新选项再设值，editable 兼容任意值）
        self._on_subject_changed()
        if problem.sub_subject:
            i = self.sub_subject_combo.findText(problem.sub_subject)
            if i >= 0:
                self.sub_subject_combo.setCurrentIndex(i)
            else:
                self.sub_subject_combo.setEditText(problem.sub_subject)

        # 知识点
        self.tags_edit.setText("，".join(problem.knowledge_tags))

        # 收藏状态
        self.favorite_btn.setChecked(problem.is_favorite)
        self.favorite_btn.setText("★ 已收藏" if problem.is_favorite else "☆ 收藏")

        # 原图预览
        self.image_label.clear()
        img_path = problem.source_image
        if img_path and Path(img_path).exists():
            try:
                from PIL import Image

                pil_img = Image.open(img_path)
                w, h = pil_img.size
                if w > _PREVIEW_MAX_WIDTH * 2:
                    ratio = _PREVIEW_MAX_WIDTH * 2 / w
                    pil_img = pil_img.resize(
                        (_PREVIEW_MAX_WIDTH * 2, int(h * ratio)),
                        Image.Resampling.LANCZOS,
                    )
                import tempfile

                tmp = tempfile.NamedTemporaryFile(
                    suffix=".png", prefix="w2r_preview_", delete=False
                )
                tmp.close()
                pil_img.convert("RGB").save(tmp.name, "PNG")
                pixmap = QPixmap(tmp.name)
                Path(tmp.name).unlink(missing_ok=True)

                if not pixmap.isNull():
                    self.image_label.setPixmap(
                        pixmap.scaledToWidth(
                            _PREVIEW_MAX_WIDTH, Qt.SmoothTransformation
                        )
                    )
                    return
            except Exception:  # noqa: BLE001
                logger.debug("PIL 预处理预览图失败，回退到原生方式")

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
        subj_data = self.subject_combo.currentData()
        # currentData 可能返回 Subject enum 或 str，统一取 value 字符串
        if isinstance(subj_data, Subject):
            subject_value = subj_data.value
        elif isinstance(subj_data, str):
            subject_value = subj_data
        else:
            subject_value = "其他"
        sub = self.sub_subject_combo.currentText().strip() or None
        tags_raw = self.tags_edit.text().strip()
        tags = [t.strip() for t in tags_raw.replace("，", ",").split(",") if t.strip()]
        self.save_requested.emit(
            self._current.id,
            self.latex_edit.toPlainText(),
            subject_value,
            sub or "",
            tags,
        )

    def _on_favorite(self) -> None:
        if self._current:
            self.favorite_requested.emit(self._current.id)

    def _on_delete(self) -> None:
        if self._current:
            self.delete_requested.emit(self._current.id)
