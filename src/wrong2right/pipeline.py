"""增量1 流水线编排：图片 → MLLM 提取 → 配图裁剪 → LaTeX 编译 → PDF。"""

from __future__ import annotations

import uuid
from pathlib import Path

from .config import AppConfig
from .core.models import Problem
from .image.cropper import crop_figure
from .latex.assembler import assemble_document
from .latex.compiler import compile_latex, LatexCompileError
from .mllm.extractor import MLLMExtractor


def process_image(
    image_path: str | Path,
    config: AppConfig,
    output_dir: str | Path | None = None,
) -> tuple[Problem, Path]:
    """处理单张错题图片，返回 (错题记录, 生成PDF路径)。

    流程：
        1. 多模态大模型识别科目/LaTeX/配图bbox
        2. 若有配图则裁剪保存
        3. 组装 .tex 并调用 xelatex 编译为 PDF
    """
    image_path = Path(image_path).resolve()
    if not image_path.exists():
        raise FileNotFoundError(f"图片不存在: {image_path}")

    data_dir = (Path.cwd() / config.data_dir).resolve()
    images_dir = data_dir / "images"
    work_dir = output_dir or (data_dir / "output")
    work_dir = Path(work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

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

    # 构造错题记录
    problem = Problem(
        id=uuid.uuid4().hex[:12],
        subject=result.subject,
        latex_content=result.latex_content,
        figure_path=figure_path,
        source_image=str(image_path),
    )

    # 3. 组装并编译
    print("[3/3] 组装 LaTeX 并编译 PDF ...")
    tex_path = work_dir / "wrongbook.tex"
    assemble_document([problem], tex_path, images_dir)
    try:
        pdf_path = compile_latex(tex_path, work_dir, engine=config.latex.engine)
    except LatexCompileError as e:
        # 编译失败时保留 .tex 供用户检查，并将日志写到工作目录
        (work_dir / "compile_error.log").write_text(e.log, encoding="utf-8")
        raise
    print(f"      完成 → {pdf_path}")
    return problem, pdf_path
