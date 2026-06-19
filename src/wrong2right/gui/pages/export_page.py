"""导出页：错题勾选 + 自动导出到 data/exports/ + 历史列表拖拽副本。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QMimeData, QUrl
from PySide6.QtGui import QDrag
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ...config import AppConfig
from ...core.models import Problem, Subject
from ...core.storage import ProblemStore
from ..workers import CompileWorker, run_in_thread


class DraggableFileList(QListWidget):
    """支持拖拽文件到外部（如桌面/文件夹）的列表。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setDragDropMode(QListWidget.DragOnly)
        self.setSelectionMode(QListWidget.SingleSelection)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item:
            return
        file_path = item.data(Qt.UserRole)
        if not file_path or not Path(file_path).exists():
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(file_path)])
        drag.setMimeData(mime)
        drag.exec_(Qt.CopyAction)


class ExportPage(QWidget):
    """错题导出页：勾选错题 → 一键导出（自动存管理） → 历史列表拖拽副本。"""

    def __init__(self, config: AppConfig, store: ProblemStore):
        super().__init__()
        self.config = config
        self.store = store
        self._workers: list = []
        self._pending_export_ids: list[str] | None = None
        self._exports_dir = (Path.cwd() / config.data_dir / "exports").resolve()
        self._exports_dir.mkdir(parents=True, exist_ok=True)
        self._build_ui()
        self._refresh_list()
        self._refresh_history()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)

        # ===== 筛选区 =====
        filter_row = QHBoxLayout()
        self.f_subject = QComboBox()
        self.f_subject.addItem("全部科目", None)
        for s in Subject:
            self.f_subject.addItem(s.value, s)
        self.f_subject.currentIndexChanged.connect(self._refresh_list)
        filter_row.addWidget(QLabel("科目:"))
        filter_row.addWidget(self.f_subject)

        self.f_unexported_only = QCheckBox("仅未导出")
        self.f_unexported_only.setChecked(True)
        self.f_unexported_only.stateChanged.connect(self._refresh_list)
        filter_row.addWidget(self.f_unexported_only)

        self.f_date_from = QDateEdit()
        self.f_date_from.setCalendarPopup(True)
        self.f_date_from.setDate(datetime.now().replace(month=1, day=1))
        self.f_date_from.setDisplayFormat("yyyy-MM-dd")
        self.f_date_from.dateChanged.connect(self._refresh_list)
        filter_row.addWidget(QLabel("从:"))
        filter_row.addWidget(self.f_date_from)

        self.f_date_to = QDateEdit()
        self.f_date_to.setCalendarPopup(True)
        self.f_date_to.setDate(datetime.now())
        self.f_date_to.setDisplayFormat("yyyy-MM-dd")
        self.f_date_to.dateChanged.connect(self._refresh_list)
        filter_row.addWidget(QLabel("到:"))
        filter_row.addWidget(self.f_date_to)

        filter_row.addStretch()
        self.btn_select_all = QPushButton("全选")
        self.btn_select_all.clicked.connect(self._select_all)
        filter_row.addWidget(self.btn_select_all)
        self.btn_select_none = QPushButton("取消全选")
        self.btn_select_none.clicked.connect(self._select_none)
        filter_row.addWidget(self.btn_select_none)
        self.btn_select_unexported = QPushButton("选中未导出")
        self.btn_select_unexported.clicked.connect(self._select_unexported)
        filter_row.addWidget(self.btn_select_unexported)

        outer.addLayout(filter_row)

        # ===== 上方：错题勾选 + PDF预览 =====
        splitter = QSplitter(Qt.Horizontal)

        # 左：错题勾选列表
        list_box = QWidget()
        list_layout = QVBoxLayout(list_box)
        list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_label = QLabel("勾选要导出的错题 (0/0)")
        list_layout.addWidget(self.list_label)
        self.check_list = QListWidget()
        list_layout.addWidget(self.check_list, stretch=1)

        export_row = QHBoxLayout()
        self.count_label = QLabel("已选: 0")
        export_row.addWidget(self.count_label)
        export_row.addStretch()
        self.btn_export = QPushButton("📄 导出为 PDF")
        self.btn_export.setStyleSheet("font-weight:bold; padding:6px 16px;")
        self.btn_export.clicked.connect(self._on_export)
        export_row.addWidget(self.btn_export)
        list_layout.addLayout(export_row)

        splitter.addWidget(list_box)

        # 右：PDF 预览
        pdf_box = QWidget()
        pdf_layout = QVBoxLayout(pdf_box)
        pdf_layout.setContentsMargins(0, 0, 0, 0)
        pdf_layout.addWidget(QLabel("PDF 预览"))
        self.pdf_view = QPdfView()
        self.pdf_doc = QPdfDocument(self)
        self.pdf_view.setDocument(self.pdf_doc)
        pdf_layout.addWidget(self.pdf_view, stretch=1)
        self.pdf_status = QLabel("尚未生成 PDF")
        self.pdf_status.setAlignment(Qt.AlignCenter)
        self.pdf_status.setStyleSheet("color:#888; padding:4px;")
        pdf_layout.addWidget(self.pdf_status)

        splitter.addWidget(pdf_box)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        outer.addWidget(splitter, stretch=2)

        # ===== 下方：导出历史（可拖拽副本） =====
        history_box = QWidget()
        h_layout = QVBoxLayout(history_box)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_label = QLabel("📋 已导出文件（拖拽到桌面/文件夹即可复制副本）")
        h_layout.addWidget(h_label)
        self.history_list = DraggableFileList()
        self.history_list.setMaximumHeight(120)
        self.history_list.itemDoubleClicked.connect(self._on_history_double)
        h_layout.addWidget(self.history_list)
        outer.addWidget(history_box)

        self.check_list.itemChanged.connect(self._update_count)

    # ---------------- 错题列表 ----------------

    def _refresh_list(self) -> None:
        subj = self.f_subject.currentData()
        unexp_only = self.f_unexported_only.isChecked()
        date_from = self.f_date_from.date().toPython()
        date_to = self.f_date_to.date().toPython()

        if unexp_only:
            problems = self.store.list_unexported(subject=subj)
        else:
            problems = self.store.list(subject=subj, limit=10000)

        filtered = [p for p in problems if date_from <= p.created_at.date() <= date_to]

        self.check_list.blockSignals(True)
        self.check_list.clear()
        for p in filtered:
            star = "★ " if p.is_favorite else ""
            exp = " ✓已导出" if p.is_exported else ""
            sub_str = f"/{p.sub_subject}" if p.sub_subject else ""
            preview = p.latex_content.replace("\n", " ").strip()[:30]
            text = f"{star}{p.created_at:%m-%d} {p.subject.value}{sub_str}{exp}  {preview}"
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, p.id)
            self.check_list.addItem(item)
        self.check_list.blockSignals(False)
        self._update_count()

    def _update_count(self) -> None:
        total = self.check_list.count()
        selected = sum(
            1 for i in range(total)
            if self.check_list.item(i).checkState() == Qt.Checked
        )
        self.list_label.setText(f"勾选要导出的错题 ({selected}/{total})")
        self.count_label.setText(f"已选: {selected}")

    def _select_all(self) -> None:
        self.check_list.blockSignals(True)
        for i in range(self.check_list.count()):
            self.check_list.item(i).setCheckState(Qt.Checked)
        self.check_list.blockSignals(False)
        self._update_count()

    def _select_none(self) -> None:
        self.check_list.blockSignals(True)
        for i in range(self.check_list.count()):
            self.check_list.item(i).setCheckState(Qt.Unchecked)
        self.check_list.blockSignals(False)
        self._update_count()

    def _select_unexported(self) -> None:
        self.check_list.blockSignals(True)
        for i in range(self.check_list.count()):
            item = self.check_list.item(i)
            pid = item.data(Qt.UserRole)
            p = self.store.get(pid)
            item.setCheckState(Qt.Checked if p and not p.is_exported else Qt.Unchecked)
        self.check_list.blockSignals(False)
        self._update_count()

    # ---------------- 导出（自动管理路径） ----------------

    def _on_export(self) -> None:
        selected_ids = []
        for i in range(self.check_list.count()):
            item = self.check_list.item(i)
            if item.checkState() == Qt.Checked:
                selected_ids.append(item.data(Qt.UserRole))
        if not selected_ids:
            self.pdf_status.setText("请先勾选要导出的错题")
            return

        problems = self.store.list_by_ids(selected_ids)
        if not problems:
            return

        # 自动生成文件名，存入 data/exports/，不弹对话框
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        count = len(problems)
        subj_str = problems[0].subject.value if len(problems) == 1 else "混合"
        out = self._exports_dir / f"错题本_{subj_str}_{count}题_{ts}.pdf"

        self.pdf_status.setText(f"正在编译 {count} 道错题...")
        self._pending_export_ids = selected_ids
        worker = CompileWorker(problems, self.config, str(out))
        worker.finished.connect(self._on_compile_done)
        worker.failed.connect(self._on_compile_fail)
        thread = run_in_thread(worker)
        self._workers.append((worker, thread))

    def _on_compile_done(self, pdf_path: str) -> None:
        self.pdf_status.setText(f"✅ 已导出: {Path(pdf_path).name}（拖拽下方列表到桌面复制）")
        if self._pending_export_ids:
            self.store.mark_exported(self._pending_export_ids)
            self._pending_export_ids = None
            self._refresh_list()
        # 加载预览
        try:
            p = Path(pdf_path)
            if p.exists():
                status = self.pdf_doc.load(str(p))
                if status == QPdfDocument.Status.Ready:
                    self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
        except Exception:
            pass
        self._refresh_history()

    def _on_compile_fail(self, err: str) -> None:
        self.pdf_status.setText(f"编译失败: {err}")
        self._pending_export_ids = None

    # ---------------- 导出历史 ----------------

    def _refresh_history(self) -> None:
        """扫描 exports 目录，列出所有 PDF（按时间倒序）。"""
        self.history_list.clear()
        pdfs = sorted(self._exports_dir.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in pdfs:
            size_kb = p.stat().st_size / 1024
            mtime = datetime.fromtimestamp(p.stat().st_mtime)
            text = f"📄 {p.name}  ({size_kb:.0f}KB, {mtime:%m-%d %H:%M})"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, str(p))
            self.history_list.addItem(item)

    def _on_history_double(self, item: QListWidgetItem) -> None:
        """双击历史项：加载到预览。"""
        path = item.data(Qt.UserRole)
        if path and Path(path).exists():
            status = self.pdf_doc.load(str(path))
            if status == QPdfDocument.Status.Ready:
                self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
                self.pdf_status.setText(f"预览: {Path(path).name}")

    def refresh(self) -> None:
        self._refresh_list()
        self._refresh_history()
