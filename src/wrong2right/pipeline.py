"""增量2+ 流水线编排：图片→MLLM提取→配图裁剪→入库；以及多题组卷编译。"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from .config import AppConfig
from .core.models import Problem
from .core.storage import ProblemStore
from .image.cropper import crop_figure
from .latex.assembler import assemble_document
from .latex.compiler import compile_latex, LatexCompileError
from .mllm.extractor import MLLMExtractor

logger = logging.getLogger("wrong2right.pipeline")


def _resolve_dirs(config: AppConfig) -> tuple[Path, Path, Path]:
    """返回 (data_dir, images_dir, output_dir)。"""
    data_dir = (Path.cwd() / config.data_dir).resolve()
    images_dir = data_dir / "images"
    output_dir = data_dir / "output"
    for d in (data_dir, images_dir, output_dir):
        d.mkdir(parents=True, exist_ok=True)
    return data_dir, images_dir, output_dir


def process_image(
    image_path: str | Path,
    config: AppConfig,
    store: ProblemStore | None = None,
    compile_preview: bool = True,
) -> list[Problem]:
    """处理一张错题图片：识别所有错题 → 逐题裁剪配图 → 入库 → (可选)编译预览。

    一张图片可能含多道题，仅处理有错误标记的错题，返回错题列表（可能为空）。
    """
    image_path = Path(image_path).resolve()
    if not image_path.exists():
        raise FileNotFoundError(f"图片不存在: {image_path}")

    _, images_dir, output_dir = _resolve_dirs(config)

    # 1. 大模型识别（返回多道错题）
    extractor = MLLMExtractor(config)
    logger.info("调用大模型识别 %s", image_path.name)
    results = extractor.extract_all(image_path)
    if not results:
        logger.info("图片中未发现错题（无错误标记）: %s", image_path.name)
        return []

    problems: list[Problem] = []
    for idx, result in enumerate(results, start=1):
        logger.info(
            "  错题%d: %s/%s tags=%s",
            idx, result.subject.value, result.sub_subject, result.knowledge_tags,
        )
        # 2. 配图裁剪
        figure_path: str | None = None
        if result.has_figure and result.figure_bbox:
            fig_name = f"fig_{uuid.uuid4().hex[:8]}.png"
            fig_out = images_dir / fig_name
            logger.debug("裁剪配图 → %s", fig_out.name)
            try:
                crop_figure(image_path, result.figure_bbox, fig_out)
                figure_path = str(fig_out)
            except Exception as e:  # noqa: BLE001
                logger.warning("配图裁剪失败，跳过: %s", e)

        problem = Problem(
            id=uuid.uuid4().hex[:12],
            subject=result.subject,
            sub_subject=result.sub_subject,
            knowledge_tags=result.knowledge_tags,
            latex_content=result.latex_content,
            error_mark=result.error_mark,
            figure_path=figure_path,
            source_image=str(image_path),
        )
        problems.append(problem)

    # 3. 入库
    if store is not None:
        for p in problems:
            store.add(p)
        logger.info("已入库 %d 道错题", len(problems))

    # 4. 可选：编译预览
    if compile_preview and problems:
        try:
            preview_pdf = export_to_pdf(problems, config, output_dir / "preview.pdf")
            logger.info("预览 PDF → %s", preview_pdf)
        except Exception as e:  # noqa: BLE001
            logger.warning("预览编译失败: %s", e)

    return problems


def export_to_pdf(
    problems: list[Problem],
    config: AppConfig,
    output_pdf: str | Path | None = None,
    title: str = "错题本",
) -> Path:
    """将多道错题组卷编译为 PDF。"""
    if not problems:
        raise ValueError("错题列表为空，无法导出")

    _, images_dir, output_dir = _resolve_dirs(config)
    pdf_path = Path(output_pdf) if output_pdf else (output_dir / "wrongbook.pdf")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    tex_path = pdf_path.with_suffix(".tex")
    logger.info("组装 %d 道错题为 %s", len(problems), tex_path.name)
    assemble_document(problems, tex_path, images_dir, title=title)
    try:
        result_pdf = compile_latex(tex_path, pdf_path.parent, engine=config.latex.engine)
    except LatexCompileError as e:
        (pdf_path.parent / "compile_error.log").write_text(e.log, encoding="utf-8")
        logger.error("LaTeX 编译失败: %s", e)
        raise
    return result_pdf


def export_unexported(
    config: AppConfig,
    store: ProblemStore,
    subject=None,
    output_pdf: str | Path | None = None,
) -> tuple[Path, int]:
    """导出某科目所有未导出错题为 PDF，并标记为已导出。

    Returns:
        (pdf_path, 导出题数)
    """
    problems = store.list_unexported(subject=subject)
    if not problems:
        raise ValueError("没有未导出的错题")

    title = f"错题本 - 新错题"
    if subject is not None:
        title = f"错题本 - {subject.value}（新错题）"

    pdf_path = export_to_pdf(problems, config, output_pdf, title=title)
    store.mark_exported([p.id for p in problems])
    return pdf_path, len(problems)
