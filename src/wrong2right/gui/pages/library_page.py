"""错题库页：筛选 + 列表 + 详情编辑。"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ...core.models import Problem, Subject, sub_subjects_of
from ...core.storage import ProblemStore

logger = logging.getLogger("wrong2right.gui")

_PREVIEW_MAX_WIDTH = 400


class FigureStatusLabel(QLabel):
    """配图状态标签：hover 时在文字附近弹出配图预览浮窗。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._figure_path: str | None = None
        self._preview_max = 320
        self._popup: QLabel | None = None
        self.setMouseTracking(True)

    def set_figure_path(self, path: str | None) -> None:
        """设置配图路径，None 表示无配图。"""
        self._figure_path = path

    def enterEvent(self, event) -> None:
        if self._figure_path and Path(self._figure_path).exists():
            self._show_preview()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hide_preview()
        super().leaveEvent(event)

    def _show_preview(self) -> None:
        """创建独立浮窗显示配图预览。"""
        self._hide_preview()
        pixmap = QPixmap(self._figure_path)
        if pixmap.isNull():
            return
        scaled = pixmap.scaled(
            self._preview_max, self._preview_max,
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        self._popup = QLabel()
        self._popup.setPixmap(scaled)
        self._popup.setWindowFlags(
            Qt.ToolTip | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        )
        self._popup.setAttribute(Qt.WA_ShowWithoutActivating)
        self._popup.setStyleSheet("border: 2px solid #76b900; border-radius: 6px; background: #16213e;")
        # 定位到标签右下方
        pos = self.mapToGlobal(self.rect().bottomRight())
        # 确保不超出屏幕
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen().geometry()
        x = min(pos.x() + 8, screen.right() - scaled.width() - 10)
        y = min(pos.y() + 4, screen.bottom() - scaled.height() - 10)
        self._popup.move(x, y)
        self._popup.show()

    def _hide_preview(self) -> None:
        if self._popup is not None:
            self._popup.close()
            self._popup.deleteLater()
            self._popup = None


class LibraryPage(QWidget):
    """错题库浏览与编辑页。"""

    problem_changed = Signal()  # 数据变化时通知刷新

    def __init__(self, store: ProblemStore):
        super().__init__()
        self.store = store
        self._current: Problem | None = None
        self._build_ui()
        self._refresh_list()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        # ===== 筛选区 =====
        filter_box = QWidget()
        f_layout = QVBoxLayout(filter_box)
        f_layout.setContentsMargins(4, 4, 4, 4)

        row1 = QHBoxLayout()
        self.f_subject = QComboBox()
        self.f_subject.addItem("全部科目", None)
        for s in Subject:
            self.f_subject.addItem(s.value, s)
        self.f_subject.currentIndexChanged.connect(self._on_subject_filter_changed)
        row1.addWidget(QLabel("科目:"))
        row1.addWidget(self.f_subject)

        self.f_sub = QComboBox()
        self.f_sub.addItem("全部子科目", None)
        self.f_sub.currentIndexChanged.connect(self._refresh_list)
        row1.addWidget(QLabel("子科目:"))
        row1.addWidget(self.f_sub)

        self.f_favorite = QCheckBox("仅收藏")
        self.f_favorite.stateChanged.connect(self._refresh_list)
        row1.addWidget(self.f_favorite)

        self.f_unexported = QCheckBox("仅未导出")
        self.f_unexported.stateChanged.connect(self._refresh_list)
        row1.addWidget(self.f_unexported)
        row1.addStretch()
        f_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.f_search = QLineEdit()
        self.f_search.setPlaceholderText("搜索知识点/LaTeX内容...")
        self.f_search.textChanged.connect(self._refresh_list)
        row2.addWidget(QLabel("搜索:"))
        row2.addWidget(self.f_search, stretch=1)

        self.f_date_from = QDateEdit()
        self.f_date_from.setCalendarPopup(True)
        self.f_date_from.setDate(datetime.now().replace(month=1, day=1))
        self.f_date_from.setDisplayFormat("yyyy-MM-dd")
        self.f_date_from.dateChanged.connect(self._refresh_list)
        row2.addWidget(QLabel("从:"))
        row2.addWidget(self.f_date_from)

        self.f_date_to = QDateEdit()
        self.f_date_to.setCalendarPopup(True)
        self.f_date_to.setDate(datetime.now())
        self.f_date_to.setDisplayFormat("yyyy-MM-dd")
        self.f_date_to.dateChanged.connect(self._refresh_list)
        row2.addWidget(QLabel("到:"))
        row2.addWidget(self.f_date_to)

        self.btn_refresh = QPushButton("🔄 刷新")
        self.btn_refresh.clicked.connect(self._refresh_list)
        row2.addWidget(self.btn_refresh)
        f_layout.addLayout(row2)

        outer.addWidget(filter_box)

        # ===== 列表 + 详情 Splitter =====
        splitter = QSplitter(Qt.Horizontal)

        # 左：错题列表
        list_box = QWidget()
        list_layout = QVBoxLayout(list_box)
        list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_label = QLabel("错题列表 (0)")
        list_layout.addWidget(self.list_label)
        self.problem_list = QListWidget()
        self.problem_list.currentItemChanged.connect(self._on_list_select)
        list_layout.addWidget(self.problem_list, stretch=1)

        # 批量操作行
        batch_row = QHBoxLayout()
        self.btn_fav_sel = QPushButton("★ 收藏选中")
        self.btn_fav_sel.clicked.connect(self._batch_favorite)
        batch_row.addWidget(self.btn_fav_sel)
        self.btn_del_sel = QPushButton("🗑 删除选中")
        self.btn_del_sel.setStyleSheet("color:#c00;")
        self.btn_del_sel.clicked.connect(self._batch_delete)
        batch_row.addWidget(self.btn_del_sel)
        list_layout.addLayout(batch_row)

        splitter.addWidget(list_box)

        # 右：详情编辑（复用 workbench 的核心逻辑）
        detail_box = self._build_detail()
        splitter.addWidget(detail_box)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        outer.addWidget(splitter, stretch=1)

    def _build_detail(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)

        form = QFormLayout()
        self.d_subject = QComboBox()
        for s in Subject:
            self.d_subject.addItem(s.value, s)
        self.d_subject.currentIndexChanged.connect(self._on_subject_changed)
        self.d_sub = QComboBox()
        self.d_sub.setEditable(True)
        self.d_tags = QLineEdit()
        self.d_tags.setPlaceholderText("知识点，逗号分隔")
        form.addRow("科目:", self.d_subject)
        form.addRow("子科目:", self.d_sub)
        form.addRow("知识点:", self.d_tags)
        layout.addLayout(form)

        # 原图 + LaTeX
        mid = QSplitter(Qt.Horizontal)
        self.d_image = QLabel("原图预览")
        self.d_image.setAlignment(Qt.AlignCenter)
        self.d_image.setMinimumWidth(250)
        self.d_image.setStyleSheet("background:#f5f5f5; border:1px solid #ddd;")
        mid.addWidget(self.d_image)

        self.d_latex = QLineEdit()  # 用多行
        from PySide6.QtWidgets import QPlainTextEdit
        self.d_latex = QPlainTextEdit()
        self.d_latex.setPlaceholderText("LaTeX 题干内容...")
        f = self.d_latex.font()
        f.setFamily("Consolas")
        f.setPointSize(10)
        self.d_latex.setFont(f)
        mid.addWidget(self.d_latex)
        mid.setStretchFactor(0, 2)
        mid.setStretchFactor(1, 3)
        layout.addWidget(mid, stretch=1)

        # 配图操作行
        fig_row = QHBoxLayout()
        fig_row.addWidget(QLabel("配图:"))
        self.d_fig_status = FigureStatusLabel()
        self.d_fig_status.setText("无")
        self.d_fig_status.setStyleSheet("color:#888;")
        fig_row.addWidget(self.d_fig_status)
        fig_row.addStretch()
        self.btn_crop = QPushButton("✂ 手动裁剪原图")
        self.btn_crop.setToolTip("在原图上拖拽选区，手动裁剪配图")
        self.btn_crop.clicked.connect(self._manual_crop)
        fig_row.addWidget(self.btn_crop)
        self.btn_del_fig = QPushButton("🗑 删除配图")
        self.btn_del_fig.setToolTip("移除当前题目的配图")
        self.btn_del_fig.clicked.connect(self._delete_figure)
        fig_row.addWidget(self.btn_del_fig)
        layout.addLayout(fig_row)

        # 底部按钮
        btn_row = QHBoxLayout()
        self.d_info = QLabel("")
        btn_row.addWidget(self.d_info)
        btn_row.addStretch()
        self.btn_fav = QPushButton("☆ 收藏")
        self.btn_fav.setCheckable(True)
        self.btn_fav.clicked.connect(self._toggle_fav)
        btn_row.addWidget(self.btn_fav)
        self.btn_save = QPushButton("💾 保存")
        self.btn_save.clicked.connect(self._save)
        btn_row.addWidget(self.btn_save)
        self.btn_del = QPushButton("🗑 删除")
        self.btn_del.setStyleSheet("color:#c00;")
        self.btn_del.clicked.connect(self._delete_current)
        btn_row.addWidget(self.btn_del)
        layout.addLayout(btn_row)

        self._set_detail_enabled(False)
        return box

    # ---------------- 筛选与列表 ----------------

    def _on_subject_filter_changed(self) -> None:
        """科目筛选变化时：更新子科目下拉（blockSignals防级联），再刷新列表。"""
        subj = self.f_subject.currentData()
        self.f_sub.blockSignals(True)
        self.f_sub.clear()
        self.f_sub.addItem("全部子科目", None)
        if subj:
            for ss in sub_subjects_of(subj):
                self.f_sub.addItem(ss, ss)
        self.f_sub.blockSignals(False)
        self._refresh_list()

    def _refresh_list(self) -> None:
        subj = self.f_subject.currentData()
        sub = self.f_sub.currentData()
        fav = self.f_favorite.isChecked()
        unexp = self.f_unexported.isChecked()
        keyword = self.f_search.text().strip().lower()

        date_from = self.f_date_from.date().toPython()
        date_to = self.f_date_to.date().toPython()

        problems = self.store.list(subject=subj, sub_subject=sub, favorite_only=fav, limit=10000)

        # 客户端二次过滤：未导出、关键词、日期
        filtered = []
        for p in problems:
            if unexp and p.is_exported:
                continue
            if keyword:
                hay = (p.latex_content + " ".join(p.knowledge_tags)).lower()
                if keyword not in hay:
                    continue
            pdate = p.created_at.date()
            if pdate < date_from or pdate > date_to:
                continue
            filtered.append(p)

        self.problem_list.clear()
        for p in filtered:
            star = "★ " if p.is_favorite else ""
            exp = " ✓" if p.is_exported else ""
            sub_str = f"/{p.sub_subject}" if p.sub_subject else ""
            preview = p.latex_content.replace("\n", " ").strip()[:30]
            text = f"{star}{p.created_at:%m-%d} {p.subject.value}{sub_str}{exp}  {preview}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, p.id)
            if p.is_exported:
                item.setForeground(Qt.GlobalColor.gray)
            self.problem_list.addItem(item)

        self.list_label.setText(f"错题列表 ({len(filtered)})")

    def _on_list_select(self, current: QListWidgetItem, _prev) -> None:
        if not current:
            self._set_detail_enabled(False)
            return
        pid = current.data(Qt.UserRole)
        problem = self.store.get(pid)
        if problem:
            self._load_detail(problem)

    # ---------------- 详情编辑 ----------------

    def _on_subject_changed(self) -> None:
        subj = self.d_subject.currentData()
        self.d_sub.clear()
        if isinstance(subj, Subject):
            for ss in sub_subjects_of(subj):
                self.d_sub.addItem(ss)

    def _set_detail_enabled(self, enabled: bool) -> None:
        for w in [self.d_subject, self.d_sub, self.d_tags, self.d_latex,
                  self.btn_save, self.btn_del, self.btn_fav,
                  self.btn_crop, self.btn_del_fig]:
            w.setEnabled(enabled)

    def _load_detail(self, problem: Problem) -> None:
        self._current = problem
        self._set_detail_enabled(True)
        self.d_info.setText(f"ID: {problem.id}  {problem.created_at:%Y-%m-%d %H:%M}")
        self.d_latex.setPlainText(problem.latex_content)

        idx = self.d_subject.findData(problem.subject)
        if idx >= 0:
            self.d_subject.setCurrentIndex(idx)
        self._on_subject_changed()
        if problem.sub_subject:
            i = self.d_sub.findText(problem.sub_subject)
            if i >= 0:
                self.d_sub.setCurrentIndex(i)
            else:
                self.d_sub.setEditText(problem.sub_subject)

        self.d_tags.setText("，".join(problem.knowledge_tags))
        self.btn_fav.setChecked(problem.is_favorite)
        self.btn_fav.setText("★ 已收藏" if problem.is_favorite else "☆ 收藏")
        self._load_image(problem.source_image)
        # 更新配图状态
        if problem.figure_path and Path(problem.figure_path).exists():
            self.d_fig_status.setText(f"已有配图: {Path(problem.figure_path).name}")
            self.d_fig_status.setStyleSheet("color:#76b900;")
            self.d_fig_status.set_figure_path(problem.figure_path)
        else:
            self.d_fig_status.setText("无配图")
            self.d_fig_status.setStyleSheet("color:#888;")
            self.d_fig_status.set_figure_path(None)

    def _load_image(self, img_path: str) -> None:
        self.d_image.clear()
        if not img_path or not Path(img_path).exists():
            self.d_image.setText("（无法加载原图）")
            return
        try:
            from PIL import Image
            pil = Image.open(img_path)
            w, h = pil.size
            if w > _PREVIEW_MAX_WIDTH * 2:
                ratio = _PREVIEW_MAX_WIDTH * 2 / w
                pil = pil.resize((_PREVIEW_MAX_WIDTH * 2, int(h * ratio)), Image.Resampling.LANCZOS)
            import tempfile
            tmp = tempfile.NamedTemporaryFile(suffix=".png", prefix="w2r_", delete=False)
            tmp.close()
            pil.convert("RGB").save(tmp.name, "PNG")
            pix = QPixmap(tmp.name)
            Path(tmp.name).unlink(missing_ok=True)
            if not pix.isNull():
                self.d_image.setPixmap(pix.scaledToWidth(_PREVIEW_MAX_WIDTH, Qt.SmoothTransformation))
                return
        except Exception:
            logger.debug("PIL 图片加载失败，回退")
        pix = QPixmap()
        pix.load(img_path)
        if not pix.isNull():
            self.d_image.setPixmap(pix.scaledToWidth(_PREVIEW_MAX_WIDTH, Qt.SmoothTransformation))
        else:
            self.d_image.setText("（无法加载原图）")

    def _manual_crop(self) -> None:
        """打开裁剪对话框，在原图上手动选区裁剪配图。"""
        if not self._current or not self._current.source_image:
            return
        if not Path(self._current.source_image).exists():
            return
        from pathlib import Path as P
        images_dir = P.cwd() / "data" / "images"
        from ..crop_dialog import CropDialog

        dialog = CropDialog(self._current.source_image, images_dir, self)
        if dialog.exec() == CropDialog.Accepted:
            out_path = dialog.get_output_path()
            if out_path:
                self.store.update(self._current.id, figure_path=out_path)
                self._current = self.store.get(self._current.id)
                self.d_fig_status.setText(f"已裁剪: {Path(out_path).name}")
                self.d_fig_status.setStyleSheet("color:#76b900;")
                self.d_fig_status.set_figure_path(out_path)

    def _delete_figure(self) -> None:
        """删除当前题目的配图。"""
        if not self._current:
            return
        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self, "删除配图", "确定删除该题目的配图吗？（不影响错题本身）",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.store.update(self._current.id, clear_figure=True)
            self._current = self.store.get(self._current.id)
            self.d_fig_status.setText("无配图")
            self.d_fig_status.setStyleSheet("color:#888;")
            self.d_fig_status.set_figure_path(None)

    def _save(self) -> None:
        if not self._current:
            return
        subj_data = self.d_subject.currentData()
        subject_value = subj_data.value if isinstance(subj_data, Subject) else str(subj_data)
        sub = self.d_sub.currentText().strip() or None
        tags_raw = self.d_tags.text().strip()
        tags = [t.strip() for t in tags_raw.replace("，", ",").split(",") if t.strip()]
        self.store.update(
            self._current.id,
            latex_content=self.d_latex.toPlainText(),
            subject=Subject.from_str(subject_value),
            sub_subject=sub,
            knowledge_tags=tags,
        )
        self.problem_changed.emit()
        self._refresh_list()

    def _toggle_fav(self) -> None:
        if not self._current:
            return
        fav = self.store.toggle_favorite(self._current.id)
        self.btn_fav.setText("★ 已收藏" if fav else "☆ 收藏")
        self.problem_changed.emit()
        self._refresh_list()

    def _delete_current(self) -> None:
        if not self._current:
            return
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "确认删除", f"确定删除该错题吗？此操作不可撤销。",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.store.delete(self._current.id)
            self._current = None
            self._set_detail_enabled(False)
            self.d_latex.clear()
            self.d_image.clear()
            self.d_image.setText("原图预览")
            self.problem_changed.emit()
            self._refresh_list()

    # ---------------- 批量操作 ----------------

    def _batch_favorite(self) -> None:
        for item in self.problem_list.selectedItems():
            pid = item.data(Qt.UserRole)
            self.store.toggle_favorite(pid)
        self.problem_changed.emit()
        self._refresh_list()

    def _batch_delete(self) -> None:
        items = self.problem_list.selectedItems()
        if not items:
            return
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "批量删除", f"确定删除选中的 {len(items)} 道错题吗？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            for item in items:
                self.store.delete(item.data(Qt.UserRole))
            self.problem_changed.emit()
            self._refresh_list()

    def refresh(self) -> None:
        """外部调用刷新。"""
        self._refresh_list()
