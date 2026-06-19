"""增量2 流水线编排：图片→MLLM提取→配图裁剪→入库；以及多题组卷编译。"""

from __future__ import annotations

import uuid
from pathlib import Path

from .config import AppConfig
from .core.models import Problem
from .core.storage import ProblemStore
from .image.cropper import crop_figure
from .latex.assembler import assemble_document
from .latex.compiler import compile_latex, LatexCompileError
from .mllm.extractor import MLLMExtractor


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
) -> Problem:
    """处理单张错题图片：识别 → 裁剪 → (可选)入库 → (可选)编译预览PDF。

    Args:
        image_path: 错题照片路径
        config: 应用配置
        store: 若提供则将错题存入数据库
        compile_preview: 是否编译单题预览 PDF

    Returns:
        构造好的错题记录
    """
    image_path = Path(image_path).resolve()
    if not image_path.exists():
        raise FileNotFoundError(f"图片不存在: {image_path}")

    _, images_dir, output_dir = _resolve_dirs(config)

    # 1. 大模型识别
    extractor = MLLMExtractor(config)
    print(f"[1/3] 正在调用大模型识别 {image_path.name} ...")
    result = extractor.extract(image_path)
    print(f"      科目: {result.subject.value} | 含配图: {result.has_figure}")

    # 2. 配图裁剪
    figure_path: str | None = None
    if result.has_figure and result.figure_bbox:
        fig_name = f"fig_{uuid.uuid4().hex[:8]}.png"
        fig_out = images_dir / fig_name
        print(f"[2/3] 裁剪配图 → {fig_out.name}")
        crop_figure(image_path, result.figure_bbox, fig_out)
        figure_path = str(fig_out)
    else:
        print("[2/3] 无配图，跳过裁剪")

    problem = Problem(
        id=uuid.uuid4().hex[:12],
        subject=result.subject,
        latex_content=result.latex_content,
        figure_path=figure_path,
        source_image=str(image_path),
    )

    # 3. 入库
    if store is not None:
        store.add(problem)
        print(f"[3/3] 已入库 (id={problem.id})")
    else:
        print("[3/3] 未提供存储，跳过入库")

    # 4. 可选：编译单题预览
    if compile_preview:
        preview_pdf = export_to_pdf([problem], config, output_dir / "preview.pdf")
        print(f"      预览 PDF → {preview_pdf}")

    return problem


def export_to_pdf(
    problems: list[Problem],
    config: AppConfig,
    output_pdf: str | Path | None = None,
) -> Path:
    """将多道错题组卷编译为 PDF。

    Args:
        problems: 错题列表
        config: 应用配置
        output_pdf: 目标 PDF 路径；默认 data/output/wrongbook.pdf

    Returns:
        生成的 PDF 路径
    """
    if not problems:
        raise ValueError("错题列表为空，无法导出")

    _, images_dir, output_dir = _resolve_dirs(config)
    pdf_path = Path(output_pdf) if output_pdf else (output_dir / "wrongbook.pdf")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    tex_path = pdf_path.with_suffix(".tex")
    assemble_document(problems, tex_path, images_dir)
    try:
        result_pdf = compile_latex(tex_path, pdf_path.parent, engine=config.latex.engine)
    except LatexCompileError as e:
        (pdf_path.parent / "compile_error.log").write_text(e.log, encoding="utf-8")
        raise
    return result_pdf
