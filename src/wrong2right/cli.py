"""增量1 命令行入口：python -m wrong2right.cli <图片路径>"""

from __future__ import annotations

import argparse
import sys

from .config import load_config
from .pipeline import process_image


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wrong2right",
        description="AI 错题整理助手：识别错题并导出 PDF",
    )
    parser.add_argument("image", help="错题图片路径")
    parser.add_argument(
        "-o", "--output-dir",
        default=None,
        help="PDF 输出目录（默认 data/output）",
    )
    args = parser.parse_args(argv)

    try:
        config = load_config()
    except RuntimeError as e:
        print(f"配置错误: {e}", file=sys.stderr)
        return 2

    try:
        problem, pdf_path = process_image(args.image, config, args.output_dir)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"处理失败: {e}", file=sys.stderr)
        return 1

    print("\n========== 处理完成 ==========")
    print(f"科目: {problem.subject.value}")
    print(f"PDF : {pdf_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
