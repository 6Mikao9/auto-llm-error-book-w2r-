"""主窗口：三栏布局 + 工具栏，编排各子组件。"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QMimeData
from PySide6.QtGui import QAction, QClipboard, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
)

from ..config import AppConfig
from ..core.models import Problem, Subject
from ..core.storage import ProblemStore
from ..gui.preview import PdfPreviewPanel
from ..gui.widgets import ProblemTree
from ..gui.workbench import Workbench
from ..gui.workers import CompileWorker, ExtractWorker, run_in_thread
from ..pipeline import export_to_pdf

logger = logging.getLogger("wrong2right.gui")
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.setWindowTitle("AI 错题整理助手")
        self.resize(1280, 820)

        # 数据库
        self.db_path = (Path.cwd() / config.data_dir / "wrong2right.db").resolve()
        self.store = ProblemStore(self.db_path)

        # 持有 worker/线程引用，防止 GC
        self._workers: list = []

        self._build_ui()
        self._refresh_tree()
        self._refresh_status()

    # ---------------- UI 构建 ----------------

    def _build_ui(self) -> None:
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.act_import = QAction("导入图片", self)
        self.act_import.setToolTip("选择错题图片进行识别")
        self.act_import.triggered.connect(self._on_import_file)
        toolbar.addAction(self.act_import)

        self.act_compile = QAction("编译预览", self)
        self.act_compile.setToolTip("编译当前错题为 PDF 并预览")
        self.act_compile.triggered.connect(self._on_compile_current)
        toolbar.addAction(self.act_compile)

        toolbar.addSeparator()

        self.act_export_all = QAction("导出错题本", self)
        self.act_export_all.setToolTip("将全部错题组卷导出为 PDF")
        self.act_export_all.triggered.connect(self._on_export_all)
        toolbar.addAction(self.act_export_all)

        self.act_export_subject = QAction("按科目导出", self)
        self.act_export_subject.triggered.connect(self._on_export_subject)
        toolbar.addAction(self.act_export_subject)

        self.act_export_new = QAction("导出新错题", self)
        self.act_export_new.setToolTip("一键导出所有未导出的错题（导出后自动标记）")
        self.act_export_new.triggered.connect(self._on_export_new)
        toolbar.addAction(self.act_export_new)

        toolbar.addSeparator()

        self.act_paste = QAction("粘贴图片(Ctrl+V)", self)
        self.act_paste.triggered.connect(self._on_paste)
        toolbar.addAction(self.act_paste)

        # 三栏
        splitter = QSplitter(Qt.Horizontal)

        self.tree = ProblemTree(self.store)
        self.tree.problem_selected.connect(self._safe(self._on_problem_selected))
        self.tree.count_changed.connect(self._refresh_status)
        splitter.addWidget(self.tree)

        self.workbench = Workbench()
        self.workbench.save_requested.connect(self._safe(self._on_save))
        self.workbench.favorite_requested.connect(self._safe(self._on_favorite))
        self.workbench.delete_requested.connect(self._safe(self._on_delete))
        splitter.addWidget(self.workbench)

        self.pdf_panel = PdfPreviewPanel()
        splitter.addWidget(self.pdf_panel)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 2)
        self.setCentralWidget(splitter)

        self.setStatusBar(QStatusBar())

        # 支持拖拽
        self.setAcceptDrops(True)

    # ---------------- 导入与识别 ----------------

    def _on_import_file(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择错题图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        for p in paths:
            self._start_extract(p)

    def _on_paste(self) -> None:
        """从剪贴板粘贴图片（微信截图后 Ctrl+V）。"""
        clip = self.clipboard()
        img = clip.image()
        if img.isNull():
            self.statusBar().showMessage("剪贴板无图片", 3000)
            return
        # 保存到临时文件再走识别流程
        tmp = Path.cwd() / self.config.data_dir / "input" / "_pasted.png"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(tmp), "PNG")
        self._start_extract(str(tmp))

    def _start_extract(self, image_path: str) -> None:
        """启动异步识别。"""
        self.statusBar().showMessage(f"正在识别 {Path(image_path).name} …")
        worker = ExtractWorker(image_path, self.config, self.store)
        worker.finished.connect(self._safe(self._on_extract_done))
        worker.failed.connect(self._safe(self._on_extract_failed))
        thread = run_in_thread(worker)
        self._workers.append((worker, thread))

    def _on_extract_done(self, problem: Problem) -> None:
        self.statusBar().showMessage(
            f"识别完成：{problem.subject.value}（已入库）", 5000
        )
        self._refresh_tree()
        # 自动选中新识别的错题
        self.tree.select_problem(problem.id)

    def _on_extract_failed(self, err: str) -> None:
        self.statusBar().showMessage("处理失败", 5000)
        QMessageBox.warning(self, "处理失败", err)

    # ---------------- 选择与编辑 ----------------

    def _on_problem_selected(self, problem_id: str) -> None:
        try:
            problem = self.store.get(problem_id)
            if problem:
                self.workbench.load_problem(problem)
        except Exception as e:  # noqa: BLE001
            logger.exception("加载错题时出错: %s", problem_id)
            self.statusBar().showMessage(f"加载失败: {e}", 5000)

    def _on_save(
        self, pid: str, latex: str, subject_value: str, sub_subject: str, tags: list[str]
    ) -> None:
        subj = Subject.from_str(subject_value)
        self.store.update(
            pid,
            latex_content=latex,
            subject=subj,
            sub_subject=sub_subject or None,
            knowledge_tags=tags,
        )
        self.statusBar().showMessage("已保存修改", 3000)
        self._refresh_tree()

    def _on_favorite(self, pid: str) -> None:
        fav = self.store.toggle_favorite(pid)
        self.statusBar().showMessage("已收藏" if fav else "已取消收藏", 3000)
        self.workbench.favorite_btn.setChecked(fav)
        self.workbench.favorite_btn.setText("★ 已收藏" if fav else "☆ 收藏")
        self._refresh_tree()
        # 重新选中保持焦点
        self.tree.select_problem(pid)

    def _on_delete(self, pid: str) -> None:
        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除错题 {pid} 吗？此操作不可撤销。",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.store.delete(pid)
            self.workbench.clear()
            self.statusBar().showMessage("已删除", 3000)
            self._refresh_tree()

    # ---------------- 编译与导出 ----------------

    def _current_problem(self) -> Problem | None:
        item = self.tree.currentItem()
        if item and item.data(0, Qt.UserRole) == "problem":
            pid = item.data(0, Qt.UserRole + 1)
            return self.store.get(pid) if pid else None
        return None

    def _on_compile_current(self) -> None:
        problem = self._current_problem()
        if not problem:
            self.statusBar().showMessage("请先选择一道错题", 3000)
            return
        out = Path.cwd() / self.config.data_dir / "output" / "preview.pdf"
        self._start_compile([problem], out)

    def _on_export_all(self) -> None:
        problems = self.store.list(limit=10000)
        if not problems:
            self.statusBar().showMessage("错题库为空", 3000)
            return
        out, _ = QFileDialog.getSaveFileName(self, "导出错题本 PDF", "错题本.pdf", "PDF (*.pdf)")
        if out:
            self._start_compile(problems, out)

    def _on_export_subject(self) -> None:
        items = [s.value for s in Subject]
        choice, ok = QInputDialog.getItem(
            self, "按科目导出", "选择科目：", items, 0, False
        )
        if not ok:
            return
        problems = self.store.list(subject=Subject.from_str(choice), limit=10000)
        if not problems:
            self.statusBar().showMessage(f"{choice} 暂无错题", 3000)
            return
        out, _ = QFileDialog.getSaveFileName(
            self, f"导出 {choice} 错题 PDF", f"{choice}.pdf", "PDF (*.pdf)"
        )
        if out:
            self._start_compile(problems, out)

    def _on_export_new(self) -> None:
        """一键导出未导出错题（可选科目），导出后自动标记。"""
        from PySide6.QtWidgets import QMessageBox

        items = ["全部科目"] + [s.value for s in Subject]
        choice, ok = QInputDialog.getItem(
            self, "导出新错题", "选择科目（全部科目则导出所有未导出）：", items, 0, False
        )
        if not ok:
            return
        subject = None if choice == "全部科目" else Subject.from_str(choice)
        problems = self.store.list_unexported(subject=subject)
        if not problems:
            self.statusBar().showMessage("没有未导出的新错题", 3000)
            return
        default_name = f"新错题_{choice}.pdf"
        out, _ = QFileDialog.getSaveFileName(
            self, "导出新错题 PDF", default_name, "PDF (*.pdf)"
        )
        if not out:
            return
        # 编译完成后标记为已导出
        self._pending_export_ids = [p.id for p in problems]
        self._start_compile(problems, out)

    def _on_compile_done(self, pdf_path: str) -> None:
        self.statusBar().showMessage(f"编译完成：{pdf_path}", 5000)
        # 若是导出新错题流程，则标记已导出
        pending = getattr(self, "_pending_export_ids", None)
        if pending:
            self.store.mark_exported(pending)
            self._pending_export_ids = None
            self._refresh_tree()
        try:
            self.pdf_panel.load_pdf(pdf_path)
        except Exception as e:  # noqa: BLE001
            logger.warning("PDF预览加载失败: %s", e)

    def _start_compile(self, problems: list[Problem], output_pdf: Path | str) -> None:
        self.statusBar().showMessage(f"正在编译 PDF（{len(problems)} 题）…")
        worker = CompileWorker(problems, self.config, str(output_pdf))
        worker.finished.connect(self._safe(self._on_compile_done))
        worker.failed.connect(self._safe(self._on_compile_failed))
        thread = run_in_thread(worker)
        self._workers.append((worker, thread))

    def _on_compile_failed(self, err: str) -> None:
        self.statusBar().showMessage("编译失败", 5000)
        QMessageBox.warning(self, "编译失败", err)

    # ---------------- 拖拽支持 ----------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if Path(p).suffix.lower() in _IMG_EXTS:
                self._start_extract(p)

    # ---------------- 辅助 ----------------

    @staticmethod
    def _safe(slot):
        """包装 slot 函数，防止未捕获异常导致事件循环崩溃。"""
        def wrapper(*args, **kwargs):
            try:
                slot(*args, **kwargs)
            except Exception as e:  # noqa: BLE001
                logger.exception("GUI 异常: %s", e)
        return wrapper

    def _refresh_tree(self) -> None:
        self.tree.reload()

    def _refresh_status(self) -> None:
        total = self.store.count()
        self.statusBar().showMessage(f"共 {total} 道错题")

    def closeEvent(self, event) -> None:
        self.store.close()
        super().closeEvent(event)
