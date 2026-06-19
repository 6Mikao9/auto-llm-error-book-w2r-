"""LaTeX 文档组装：将题目拼装为可编译的 .tex 文件。"""

from __future__ import annotations

from pathlib import Path

from ..core.models import Problem

_TEMPLATES_DIR = Path(__file__).parent / "templates"


def _load_preamble() -> str:
    """从 templates/preamble.tex 读取导言区，保持模板单一数据源。"""
    return (_TEMPLATES_DIR / "preamble.tex").read_text(encoding="utf-8")


def assemble_document(
    problems: list[Problem],
    output_tex: Path,
    images_dir: Path,
    title: str = "错题本",
) -> Path:
    """将多道错题组装为一份 .tex 文档。

    Args:
        problems: 错题列表
        output_tex: 输出 .tex 路径
        images_dir: 配图所在目录（用于设置 \\graphicspath）
        title: 文档标题
    """
    lines: list[str] = []
    lines.append(_load_preamble())
    abs_images = images_dir.resolve().as_posix()
    lines.append(rf"\graphicspath{{{{{abs_images}/}}}}")
    lines.append(r"\begin{document}")
    lines.append(rf"\title{{{title}}}")
    lines.append(r"\maketitle")

    for idx, p in enumerate(problems, start=1):
        # 标题：科目 / 子科目
        header = f"第 {idx} 题（{p.subject.value}"
        if p.sub_subject:
            header += f" · {p.sub_subject}"
        header += "）"
        lines.append(f"\\section*{{{header}}}")
        lines.append("")

        # 收藏标记
        if p.is_favorite:
            lines.append(r"\noindent\textcolor{red}{$\bigstar$ 收藏}")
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

        if p.knowledge_tags:
            lines.append(r"\vspace{0.3em}")
            lines.append(
                r"\noindent\textcolor{gray}{\small 知识点："
                + "，".join(p.knowledge_tags)
                + "}"
            )
            lines.append("")

        lines.append(r"\hrule\vspace{1em}")
        lines.append("")

    lines.append(r"\end{document}")

    output_tex.parent.mkdir(parents=True, exist_ok=True)
    output_tex.write_text("\n".join(lines), encoding="utf-8")
    return output_tex
