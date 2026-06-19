"""LaTeX 编译器：subprocess 调用本地 xelatex 静默编译。"""

from __future__ import annotations

import subprocess
from pathlib import Path


class LatexCompileError(RuntimeError):
    """LaTeX 编译失败。"""

    def __init__(self, message: str, log: str = ""):
        super().__init__(message)
        self.log = log


def compile_latex(
    tex_path: Path,
    output_dir: Path,
    engine: str = "xelatex",
) -> Path:
    """调用本地 LaTeX 引擎编译 .tex → .pdf。

    Args:
        tex_path: .tex 文件路径
        output_dir: 输出目录（PDF 与日志将生成于此）
        engine: LaTeX 引擎命令名，默认 xelatex

    Returns:
        生成的 PDF 路径

    Raises:
        LatexCompileError: 编译失败时抛出，附带日志内容
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    # cwd 设为 tex 所在目录，因此只需传文件名（避免相对/绝对路径混淆）
    tex_filename = tex_path.name
    cmd = [
        engine,
        "-interaction=nonstopmode",
        "-halt-on-error",
        f"-output-directory={output_dir.resolve().as_posix()}",
        tex_filename,
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=str(tex_path.parent.resolve()),
        encoding="utf-8",
        errors="replace",
    )

    pdf_path = output_dir / (tex_path.stem + ".pdf")
    if result.returncode != 0 or not pdf_path.exists():
        log_path = output_dir / (tex_path.stem + ".log")
        log_text = ""
        if log_path.exists():
            log_text = log_path.read_text(encoding="utf-8", errors="replace")
        raise LatexCompileError(
            f"{engine} 编译失败 (返回码 {result.returncode})",
            log=log_text or result.stdout,
        )
    return pdf_path
