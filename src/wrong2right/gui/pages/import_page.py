"""导入页：拖拽/粘贴/文件选择 → 并发识别队列 → 进度显示。"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...config import AppConfig
from ...core.storage import ProblemStore
from ..workers import ExtractWorker, run_in_thread

logger = logging.getLogger("wrong2right.gui")

_IMG_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class ImportPage(QWidget):
    """错题导入页：支持拖拽/粘贴/文件选择，多图并发处理。"""

    problem_imported = Signal(str)  # 导入成功时发出 problem_id

    def __init__(self, config: AppConfig, store: ProblemStore):
        super().__init__()
        self.config = config
        self.store = store
        self._workers: list = []
        self._pending = 0
        self._build_ui()
        self.setAcceptDrops(True)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # 提示区
        hint = QLabel(
            "拖拽错题图片到此处  |  Ctrl+V 粘贴截图  |  点击「选择图片」导入\n"
            "支持一次拖入多张，将自动排队识别"
        )
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet(
            "QLabel{background:#f0f7ff; border:2px dashed #4a90d9; border-radius:8px;"
            " padding:30px; font-size:14px; color:#333;}"
        )
        hint.setMinimumHeight(140)
        layout.addWidget(hint)

        # 按钮行
        btn_row = QHBoxLayout()
        self.btn_file = QPushButton("📁 选择图片")
        self.btn_file.clicked.connect(self._on_select_files)
        btn_row.addWidget(self.btn_file)

        self.btn_paste = QPushButton("📋 粘贴 (Ctrl+V)")
        self.btn_paste.clicked.connect(self._on_paste)
        btn_row.addWidget(self.btn_paste)

        self.btn_clear = QPushButton("🗑 清空列表")
        self.btn_clear.clicked.connect(self._on_clear)
        btn_row.addWidget(self.btn_clear)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # 进度条
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # 处理队列列表
        layout.addWidget(QLabel("处理队列："))
        self.queue_list = QListWidget()
        self.queue_list.setMinimumHeight(200)
        layout.addWidget(self.queue_list, stretch=1)

    # ---------------- 导入入口 ----------------

    def import_images(self, paths: list[str]) -> None:
        """批量导入图片，逐个排队处理。"""
        for p in paths:
            if Path(p).suffix.lower() in _IMG_EXTS:
                self._start_extract(p)

    def _on_select_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择错题图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if paths:
            self.import_images(paths)

    def _on_paste(self) -> None:
        clip = self.clipboard()
        img = clip.image()
        if img.isNull():
            self._add_queue_item("（剪贴板无图片）", "skip")
            return
        tmp = Path.cwd() / self.config.data_dir / "input" / "_pasted.png"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(tmp), "PNG")
        self._start_extract(str(tmp))

    def _on_clear(self) -> None:
        self.queue_list.clear()

    # ---------------- 异步处理 ----------------

    def _start_extract(self, image_path: str) -> None:
        name = Path(image_path).name
        item = QListWidgetItem(f"⏳ 排队中: {name}")
        self.queue_list.insertItem(0, item)
        self._pending += 1
        self._update_progress()

        worker = ExtractWorker(image_path, self.config, self.store)
        worker.finished.connect(lambda problems, it=item: self._on_done(problems, it))
        worker.failed.connect(lambda e, it=item: self._on_fail(e, it))
        thread = run_in_thread(worker)
        self._workers.append((worker, thread))

    def _on_done(self, problems: list, item: QListWidgetItem) -> None:
        if not problems:
            item.setText("⚪ 未发现错题（无错误标记，可能都做对了）")
        else:
            names = [f"{p.subject.value}/{p.sub_subject or ''}" for p in problems]
            item.setText(f"✅ {len(problems)}道错题: {', '.join(names)}")
            for p in problems:
                self.problem_imported.emit(p.id)
        self._pending -= 1
        self._update_progress()

    def _on_fail(self, err: str, item: QListWidgetItem) -> None:
        item.setText(f"❌ 失败: {err[:60]}")
        self._pending -= 1
        self._update_progress()

    def _update_progress(self) -> None:
        if self._pending > 0:
            self.progress.setVisible(True)
            total = self.queue_list.count()
            done = total - self._pending
            self.progress.setMaximum(total if total > 0 else 1)
            self.progress.setValue(done)
            self.progress.setFormat(f"处理中... {done}/{total}")
        else:
            self.progress.setVisible(False)

    def _add_queue_item(self, text: str, _tag: str = "") -> None:
        self.queue_list.insertItem(0, QListWidgetItem(text))

    # ---------------- 拖拽 ----------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = []
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if Path(p).suffix.lower() in _IMG_EXTS:
                paths.append(p)
        if paths:
            self.import_images(paths)
