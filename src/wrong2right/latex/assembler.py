"""LaTeX 文档组装：将题目拼装为可编译的 .tex 文件。"""

from __future__ import annotations

from pathlib import Path

from ..core.models import Problem

_TEMPLATES_DIR = Path(__file__).parent / "templates"


def _load_preamble() -> str:
    """从 templates/preamble.tex 读取导言区，保持模板单一数据源。"""
    return (_TEMPLATES_DIR / "preamble.tex").read_text(encoding="utf-8")


# 图形搜索路径：允许 .tex 在 output 目录引用 data/images 下的配图
# 编译时通过 graphicspath 指向图片实际目录，保证 \includegraphics 可解析


def assemble_document(
    problems: list[Problem],
    output_tex: Path,
    images_dir: Path,
) -> Path:
    """将多道错题组装为一份 .tex 文档。

    Args:
        problems: 错题列表
        output_tex: 输出 .tex 路径
        images_dir: 配图所在目录（用于设置 \\graphicspath）
    """
    lines: list[str] = []
    lines.append(_load_preamble())
    # 设置图形搜索路径，使 \includegraphics{fig_xxx.png} 能找到配图
    abs_images = images_dir.resolve().as_posix()
    lines.append(rf"\graphicspath{{{{{abs_images}/}}}}")
    lines.append(r"\begin{document}")
    lines.append(r"\title{错题本}")
    lines.append(r"\maketitle")

    for idx, p in enumerate(problems, start=1):
        lines.append(f"\\section*{{第 {idx} 题（{p.subject.value}）}}")
        lines.append("")
        lines.append(p.latex_content)
        lines.append("")
        if p.figure_path:
            fig_name = Path(p.figure_path).name
            lines.append(r"\begin{figure}[h]")
            lines.append(r"\centering")
            lines.append(rf"\includegraphics[width=0.6\textwidth]{{{fig_name}}}")
            lines.append(r"\end{figure}")
            lines.append("")
        if p.tags:
            lines.append(r"\vspace{0.3em}")
            lines.append(r"\noindent\textcolor{gray}{\small 易错点："
                         + "，".join(p.tags) + "}")
            lines.append("")
        lines.append(r"\hrule\vspace{1em}")
        lines.append("")

    lines.append(r"\end{document}")

    output_tex.parent.mkdir(parents=True, exist_ok=True)
    output_tex.write_text("\n".join(lines), encoding="utf-8")
    return output_tex
