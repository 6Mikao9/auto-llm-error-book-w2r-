"""命令行入口（增量2）。

子命令：
    add <image>            识别错题并入库
    list [subject]         列出错题（可按科目过滤）
    stats                  各科目错题数量统计
    export [ids...]        导出错题为 PDF（不指定 id 则导出全部）
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import load_config
from .core.models import Subject
from .core.storage import ProblemStore
from .pipeline import export_to_pdf, process_image

_DB_NAME = "wrong2right.db"


def _store_path(config) -> Path:
    return (Path.cwd() / config.data_dir / _DB_NAME).resolve()


# ---------------- 子命令实现 ----------------


def _cmd_add(args, config) -> int:
    store = ProblemStore(_store_path(config))
    try:
        problem = process_image(
            args.image, config, store=store, compile_preview=not args.no_preview
        )
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    print("\n========== 已添加错题 ==========")
    print(f"ID  : {problem.id}")
    print(f"科目: {problem.subject.value}")
    return 0


def _cmd_list(args, config) -> int:
    subject = Subject.from_str(args.subject) if args.subject else None
    with ProblemStore(_store_path(config)) as store:
        problems = store.list(subject=subject, limit=args.limit)
    if not problems:
        print("（暂无错题）")
        return 0
    print(f"共 {len(problems)} 道错题：")
    print("-" * 72)
    for p in problems:
        tags = f"  [{','.join(p.tags)}]" if p.tags else ""
        print(f"{p.id}  {p.subject.value:<8}  {p.created_at:%Y-%m-%d}{tags}")
        preview = p.latex_content.replace("\n", " ")[:40]
        print(f"         {preview}...")
    return 0


def _cmd_stats(args, config) -> int:
    with ProblemStore(_store_path(config)) as store:
        stats = store.stats()
        total = sum(stats.values())
    if not stats:
        print("（暂无错题）")
        return 0
    print(f"错题本统计（共 {total} 道）：")
    print("-" * 30)
    for subj in Subject:
        count = stats.get(subj.value, 0)
        if count:
            print(f"  {subj.value:<12} {count}")
    return 0


def _cmd_export(args, config) -> int:
    with ProblemStore(_store_path(config)) as store:
        if args.ids:
            problems = store.list_by_ids(args.ids)
        else:
            subject = Subject.from_str(args.subject) if args.subject else None
            problems = store.list(subject=subject, limit=10000)
    if not problems:
        print("（无可导出的错题）")
        return 1
    try:
        pdf_path = export_to_pdf(problems, config, args.output)
    except Exception as e:  # noqa: BLE001
        print(f"导出失败: {e}", file=sys.stderr)
        return 1
    print(f"\n========== 导出完成 ==========")
    print(f"题目数: {len(problems)}")
    print(f"PDF   : {pdf_path}")
    return 0


# ---------------- 参数解析 ----------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wrong2right",
        description="AI 错题整理助手：识别错题并导出 PDF",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # add
    p_add = sub.add_parser("add", help="识别错题图片并入库")
    p_add.add_argument("image", help="错题图片路径")
    p_add.add_argument("--no-preview", action="store_true", help="不生成单题预览PDF")
    p_add.set_defaults(func=_cmd_add)

    # list
    p_list = sub.add_parser("list", help="列出错题")
    p_list.add_argument(
        "subject", nargs="?", default=None, help="按科目过滤（可选）"
    )
    p_list.add_argument("--limit", type=int, default=50, help="最多显示条数")
    p_list.set_defaults(func=_cmd_list)

    # stats
    p_stats = sub.add_parser("stats", help="各科目错题统计")
    p_stats.set_defaults(func=_cmd_stats)

    # export
    p_exp = sub.add_parser("export", help="导出错题为 PDF")
    p_exp.add_argument("ids", nargs="*", help="错题 ID 列表（不指定则导出全部）")
    p_exp.add_argument("-s", "--subject", default=None, help="按科目导出")
    p_exp.add_argument("-o", "--output", default=None, help="输出 PDF 路径")
    p_exp.set_defaults(func=_cmd_export)

    # gui
    p_gui = sub.add_parser("gui", help="启动图形界面")
    p_gui.set_defaults(func=_cmd_gui)

    return parser


def _cmd_gui(args, config) -> int:
    """启动 PySide6 图形界面。"""
    from .gui.app import main as gui_main

    return gui_main()


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config()
    except RuntimeError as e:
        print(f"配置错误: {e}", file=sys.stderr)
        return 2

    try:
        return args.func(args, config)
    except Exception as e:  # noqa: BLE001
        print(f"处理失败: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
