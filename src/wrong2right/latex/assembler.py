"""LaTeX 文档组装：将题目拼装为可编译的 .tex 文件。"""

from __future__ import annotations

import re
from pathlib import Path

from ..core.models import Problem

_TEMPLATES_DIR = Path(__file__).parent / "templates"


def _load_preamble() -> str:
    """从 templates/preamble.tex 读取导言区，保持模板单一数据源。"""
    return (_TEMPLATES_DIR / "preamble.tex").read_text(encoding="utf-8")


def _sanitize_latex_content(content: str) -> str:
    """清理大模型输出的 LaTeX 内容，修复常见的编译失败问题。

    处理顺序很重要：先处理填空下划线，再处理其他特殊字符。
    注意：不在 $...$ / $$...$$ 数学环境内的内容才需要转义。
    """
    # 1. 连续下划线（填空符）→ 下划线填空线
    #    2个及以上连续下划线视为填空符，替换为 \underline{\hspace{2em}}
    content = re.sub(r"_{2,}", r"\\underline{\\hspace{2em}}", content)

    # 2. 单个裸下划线（不在数学环境内、不在命令中）
    #    按段处理：识别 $...$ 和 $$...$$ 区间，只处理区间外的裸 _
    result_parts: list[str] = []
    pos = 0
    # 用正则切分出数学环境和普通文本
    pattern = re.compile(r"(\$\$.*?\$\$|\$.*?\$|\\\(.*?\\\)|\\\[.*?\\\])", re.DOTALL)
    for match in pattern.finditer(content):
        # 数学环境前的普通文本
        text_before = content[pos:match.start()]
        result_parts.append(_escape_text_underscores(text_before))
        # 数学环境内原样保留
        result_parts.append(match.group(0))
        pos = match.end()
    # 末尾普通文本
    result_parts.append(_escape_text_underscores(content[pos:]))
    return "".join(result_parts)


def _escape_text_underscores(text: str) -> str:
    """转义普通文本中的裸下划线，但不影响已转义的 \\_ 和命令如 \\textbf。"""
    # 不转义已有的 \_ 和命令中的 _
    # 简单策略：只转义前面不是反斜杠的 _
    return re.sub(r"(?<!\\)_", r"\\_", text)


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

        # 清理 LaTeX 内容后插入
        sanitized = _sanitize_latex_content(p.latex_content)
        lines.append(sanitized)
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
