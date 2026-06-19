"""命令行入口。

子命令：
    add <image>               识别错题并入库
    list [subject]            列出错题（可按科目过滤）
    stats                     各科目错题数量统计
    export [ids...]           导出错题为 PDF（不指定 id 则导出全部）
    export-new [subject]      一键导出某科目所有未导出错题（导出后自动标记）
    delete <id>               删除一道错题
    favorite <id>             切换收藏状态
    gui                       启动图形界面
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import load_config
from .core.models import Subject
from .core.storage import ProblemStore
from .logging_config import setup_logging
from .pipeline import export_to_pdf, export_unexported, process_image

_DB_NAME = "wrong2right.db"


def _store_path(config) -> Path:
    return (Path.cwd() / config.data_dir / _DB_NAME).resolve()


# ---------------- 子命令实现 ----------------


def _cmd_add(args, config) -> int:
    setup_logging(Path.cwd() / config.data_dir / "logs")
    store = ProblemStore(_store_path(config))
    try:
        problems = process_image(
            args.image, config, store=store, compile_preview=not args.no_preview
        )
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1
    if not problems:
        print("\n========== 未发现错题 ==========")
        print("图片中没有识别到错误标记（叉号/红笔批注等），可能所有题都做对了。")
        return 0
    print(f"\n========== 已添加 {len(problems)} 道错题 ==========")
    for i, p in enumerate(problems, 1):
        print(f"[{i}] ID: {p.id}  {p.subject.value}", end="")
        if p.sub_subject:
            print(f" / {p.sub_subject}", end="")
        if p.knowledge_tags:
            print(f"  知识点: {', '.join(p.knowledge_tags)}", end="")
        print()
    return 0


def _cmd_list(args, config) -> int:
    subject = Subject.from_str(args.subject) if args.subject else None
    with ProblemStore(_store_path(config)) as store:
        problems = store.list(
            subject=subject, favorite_only=args.favorite, limit=args.limit
        )
    if not problems:
        print("（暂无错题）")
        return 0
    print(f"共 {len(problems)} 道错题：")
    print("-" * 72)
    for p in problems:
        star = "★ " if p.is_favorite else "  "
        exp = " [已导出]" if p.is_exported else ""
        sub = f"/{p.sub_subject}" if p.sub_subject else ""
        print(f"{star}{p.id}  {p.subject.value}{sub}  {p.created_at:%m-%d}{exp}")
        preview = p.latex_content.replace("\n", " ")[:36]
        print(f"      {preview}...")
    return 0


def _cmd_stats(args, config) -> int:
    with ProblemStore(_store_path(config)) as store:
        stats = store.stats()
        total = sum(s["total"] for s in stats.values())
    if not stats:
        print("（暂无错题）")
        return 0
    print(f"错题本统计（共 {total} 道）：")
    print("-" * 50)
    print(f"{'科目':<14}{'总数':>6}{'未导出':>8}{'收藏':>6}")
    print("-" * 50)
    for subj in Subject:
        if subj.value in stats:
            s = stats[subj.value]
            print(f"{subj.value:<14}{s['total']:>6}{s['unexported']:>8}{s['favorites']:>6}")
    return 0


def _cmd_export(args, config) -> int:
    setup_logging(Path.cwd() / config.data_dir / "logs")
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


def _cmd_export_new(args, config) -> int:
    """一键导出某科目所有未导出错题。"""
    setup_logging(Path.cwd() / config.data_dir / "logs")
    subject = Subject.from_str(args.subject) if args.subject else None
    with ProblemStore(_store_path(config)) as store:
        try:
            pdf_path, count = export_unexported(config, store, subject, args.output)
        except ValueError as e:
            print(f"（{e}）")
            return 1
    scope = subject.value if subject else "全部科目"
    print(f"\n========== 新错题导出完成 ==========")
    print(f"范围  : {scope}")
    print(f"题目数: {count}（已自动标记为已导出）")
    print(f"PDF   : {pdf_path}")
    return 0


def _cmd_delete(args, config) -> int:
    with ProblemStore(_store_path(config)) as store:
        ok = store.delete(args.id)
    if ok:
        print(f"已删除错题 {args.id}")
        return 0
    print(f"未找到错题 {args.id}", file=sys.stderr)
    return 1


def _cmd_favorite(args, config) -> int:
    with ProblemStore(_store_path(config)) as store:
        fav = store.toggle_favorite(args.id)
    state = "已收藏" if fav else "已取消收藏"
    print(f"{state}: {args.id}")
    return 0


def _cmd_gui(args, config) -> int:
    setup_logging(Path.cwd() / config.data_dir / "logs")
    from .gui.app import main as gui_main

    return gui_main()


# ---------------- 参数解析 ----------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wrong2right",
        description="AI 错题整理助手（11408考研）：识别错题并导出 PDF",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # add
    p_add = sub.add_parser("add", help="识别错题图片并入库")
    p_add.add_argument("image", help="错题图片路径")
    p_add.add_argument("--no-preview", action="store_true", help="不生成单题预览PDF")
    p_add.set_defaults(func=_cmd_add)

    # list
    p_list = sub.add_parser("list", help="列出错题")
    p_list.add_argument("subject", nargs="?", default=None, help="按科目过滤（可选）")
    p_list.add_argument("--favorite", action="store_true", help="仅显示收藏")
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

    # export-new
    p_expnew = sub.add_parser("export-new", help="一键导出某科目所有未导出错题")
    p_expnew.add_argument(
        "subject", nargs="?", default=None, help="科目（不指定则导出全部未导出）"
    )
    p_expnew.add_argument("-o", "--output", default=None, help="输出 PDF 路径")
    p_expnew.set_defaults(func=_cmd_export_new)

    # delete
    p_del = sub.add_parser("delete", help="删除一道错题")
    p_del.add_argument("id", help="错题 ID")
    p_del.set_defaults(func=_cmd_delete)

    # favorite
    p_fav = sub.add_parser("favorite", help="切换收藏状态")
    p_fav.add_argument("id", help="错题 ID")
    p_fav.set_defaults(func=_cmd_favorite)

    # gui
    p_gui = sub.add_parser("gui", help="启动图形界面")
    p_gui.set_defaults(func=_cmd_gui)

    return parser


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
