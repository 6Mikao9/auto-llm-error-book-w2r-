"""后台异步 Worker：避免大模型调用与 LaTeX 编译阻塞 UI 主线程。"""

from __future__ import annotations

import logging
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from ..config import AppConfig
from ..core.models import Problem
from ..core.storage import ProblemStore
from ..pipeline import export_to_pdf
from ..pipeline import process_image

logger = logging.getLogger("wrong2right.gui.worker")


class ExtractWorker(QObject):
    """异步识别一张错题图片（可能含多道错题）。"""

    finished = Signal(list)   # 成功，传 list[Problem]
    failed = Signal(str)      # 失败原因

    def __init__(self, image_path: str, config: AppConfig, store: ProblemStore):
        super().__init__()
        self.image_path = image_path
        self.config = config
        self.store = store

    def run(self) -> None:
        logger.info("Worker 开始处理图片: %s", self.image_path)
        try:
            problems = process_image(
                self.image_path,
                self.config,
                store=self.store,
                compile_preview=False,
            )
            logger.info("Worker 处理完成: %d 道错题", len(problems))
            self.finished.emit(problems)
        except Exception as e:  # noqa: BLE001
            tb = traceback.format_exc()
            logger.error("Worker 处理失败:\n%s", tb)
            self.failed.emit(f"{e}\n\n[详细日志见 data/logs/app.log]")


class CompileWorker(QObject):
    """异步编译错题列表为 PDF。"""

    finished = Signal(str)   # PDF 路径
    failed = Signal(str)     # 失败原因

    def __init__(
        self,
        problems: list[Problem],
        config: AppConfig,
        output_pdf: str | Path | None = None,
    ):
        super().__init__()
        self.problems = problems
        self.config = config
        self.output_pdf = output_pdf

    def run(self) -> None:
        logger.info("Worker 开始编译 %d 道错题", len(self.problems))
        try:
            pdf_path = export_to_pdf(self.problems, self.config, self.output_pdf)
            logger.info("Worker 编译完成: %s", pdf_path)
            self.finished.emit(str(pdf_path))
        except Exception as e:  # noqa: BLE001
            tb = traceback.format_exc()
            logger.error("Worker 编译失败:\n%s", tb)
            self.failed.emit(f"{e}\n\n[详细日志见 data/logs/app.log]")


def run_in_thread(worker: QObject) -> QThread:
    """把 worker 移入新线程运行，返回线程对象（调用方需持有引用防止 GC）。"""
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    # 线程结束后自动清理
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    thread.finished.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)
    thread.start()
    return thread
