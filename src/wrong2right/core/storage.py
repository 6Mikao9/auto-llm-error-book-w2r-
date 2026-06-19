"""SQLite 错题存储层（支持子科目/知识点/收藏/导出状态，线程安全）。"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from .models import Problem, Subject

logger = logging.getLogger("wrong2right.storage")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS problems (
    id              TEXT PRIMARY KEY,
    subject         TEXT NOT NULL,
    sub_subject     TEXT,
    knowledge_tags  TEXT NOT NULL DEFAULT '[]',
    latex_content   TEXT NOT NULL,
    error_mark      TEXT,
    figure_path     TEXT,
    source_image    TEXT NOT NULL,
    is_favorite     INTEGER NOT NULL DEFAULT 0,
    is_exported     INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_problems_subject ON problems(subject);
CREATE INDEX IF NOT EXISTS idx_problems_sub ON problems(sub_subject);
CREATE INDEX IF NOT EXISTS idx_problems_favorite ON problems(is_favorite);
CREATE INDEX IF NOT EXISTS idx_problems_exported ON problems(is_exported);
CREATE INDEX IF NOT EXISTS idx_problems_created ON problems(created_at);
"""


class ProblemStore:
    """错题库 CRUD（线程安全，可在 GUI 子线程中调用）。"""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False 允许跨线程使用连接，
        # 配合 _lock 互斥锁保证并发安全（GUI worker 子线程会访问）
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            str(self.db_path), check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()
        # 数据库迁移：为旧表补充 error_mark 列
        self._migrate()

    def _migrate(self) -> None:
        """向前兼容：检查并补充新增列。"""
        cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(problems)")}
        if "error_mark" not in cols:
            self._conn.execute("ALTER TABLE problems ADD COLUMN error_mark TEXT")
            self._conn.commit()
            logger.info("数据库迁移：已添加 error_mark 列")

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "ProblemStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def add(self, problem: Problem) -> None:
        """新增一道错题。若 id 已存在则忽略。"""
        with self._lock:
            self._conn.execute(
            "INSERT OR IGNORE INTO problems "
            "(id, subject, sub_subject, knowledge_tags, latex_content, "
            " error_mark, figure_path, source_image, is_favorite, is_exported, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                problem.id,
                problem.subject.value,
                problem.sub_subject,
                json.dumps(problem.knowledge_tags, ensure_ascii=False),
                problem.latex_content,
                problem.error_mark,
                problem.figure_path,
                problem.source_image,
                int(problem.is_favorite),
                int(problem.is_exported),
                problem.created_at.isoformat(),
            ),
            )
            self._conn.commit()
        logger.debug("已添加错题 id=%s subject=%s", problem.id, problem.subject.value)

    def get(self, problem_id: str) -> Problem | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM problems WHERE id = ?", (problem_id,)
            ).fetchone()
        return _row_to_problem(row) if row else None

    def list(
        self,
        subject: Subject | None = None,
        sub_subject: str | None = None,
        favorite_only: bool = False,
        limit: int = 100,
    ) -> list[Problem]:
        """列出错题，可按科目/子科目/收藏过滤，按创建时间倒序。"""
        clauses: list[str] = []
        params: list = []
        if subject is not None:
            clauses.append("subject = ?")
            params.append(subject.value)
        if sub_subject is not None:
            clauses.append("sub_subject = ?")
            params.append(sub_subject)
        if favorite_only:
            clauses.append("is_favorite = 1")
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM problems{where} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
        return [_row_to_problem(r) for r in rows]

    def list_unexported(
        self, subject: Subject | None = None, limit: int = 10000
    ) -> list[Problem]:
        """列出未导出的错题（可按科目过滤）。"""
        with self._lock:
            if subject is None:
                rows = self._conn.execute(
                    "SELECT * FROM problems WHERE is_exported = 0 "
                    "ORDER BY created_at ASC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM problems WHERE is_exported = 0 AND subject = ? "
                    "ORDER BY created_at ASC LIMIT ?",
                    (subject.value, limit),
                ).fetchall()
        return [_row_to_problem(r) for r in rows]

    def list_by_ids(self, ids: list[str]) -> list[Problem]:
        """按 id 列表批量取出（用于组卷）。保持传入顺序。"""
        if not ids:
            return []
        placeholders = ",".join("?" * len(ids))
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM problems WHERE id IN ({placeholders})", ids
            ).fetchall()
        by_id = {r["id"]: _row_to_problem(r) for r in rows}
        return [by_id[i] for i in ids if i in by_id]

    def update(
        self,
        problem_id: str,
        *,
        latex_content: str | None = None,
        subject: Subject | None = None,
        sub_subject: str | None = None,
        knowledge_tags: list[str] | None = None,
        figure_path: str | None = None,
        clear_figure: bool = False,
    ) -> bool:
        """更新错题内容（仅更新非 None 字段）。返回是否命中。

        Args:
            clear_figure: 为 True 时将 figure_path 设为 NULL（删除配图）
        """
        sets: list[str] = []
        params: list = []
        if latex_content is not None:
            sets.append("latex_content = ?")
            params.append(latex_content)
        if subject is not None:
            sets.append("subject = ?")
            params.append(subject.value)
        if sub_subject is not None:
            sets.append("sub_subject = ?")
            params.append(sub_subject)
        if knowledge_tags is not None:
            sets.append("knowledge_tags = ?")
            params.append(json.dumps(knowledge_tags, ensure_ascii=False))
        if figure_path is not None:
            sets.append("figure_path = ?")
            params.append(figure_path)
        if clear_figure:
            sets.append("figure_path = NULL")
        if not sets:
            return False
        params.append(problem_id)
        with self._lock:
            cur = self._conn.execute(
                f"UPDATE problems SET {', '.join(sets)} WHERE id = ?", params
            )
            self._conn.commit()
        return cur.rowcount > 0

    def toggle_favorite(self, problem_id: str) -> bool:
        """切换收藏状态，返回切换后是否为收藏。"""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE problems SET is_favorite = 1 - is_favorite WHERE id = ?",
                (problem_id,),
            )
            self._conn.commit()
            if cur.rowcount == 0:
                return False
            row = self._conn.execute(
                "SELECT is_favorite FROM problems WHERE id = ?", (problem_id,)
            ).fetchone()
        fav = bool(row["is_favorite"]) if row else False
        logger.debug("切换收藏 id=%s -> %s", problem_id, fav)
        return fav

    def mark_exported(self, problem_ids: list[str]) -> int:
        """标记多道错题为已导出。返回受影响行数。"""
        if not problem_ids:
            return 0
        placeholders = ",".join("?" * len(problem_ids))
        with self._lock:
            cur = self._conn.execute(
                f"UPDATE problems SET is_exported = 1 WHERE id IN ({placeholders})",
                problem_ids,
            )
            self._conn.commit()
        logger.info("标记 %d 道错题为已导出", cur.rowcount)
        return cur.rowcount

    def reset_export_status(self, subject: Subject | None = None) -> int:
        """重置导出状态（全部或某科目）。返回受影响行数。"""
        with self._lock:
            if subject is None:
                cur = self._conn.execute("UPDATE problems SET is_exported = 0")
            else:
                cur = self._conn.execute(
                    "UPDATE problems SET is_exported = 0 WHERE subject = ?",
                    (subject.value,),
                )
            self._conn.commit()
        return cur.rowcount

    def delete(self, problem_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM problems WHERE id = ?", (problem_id,))
            self._conn.commit()
        ok = cur.rowcount > 0
        if ok:
            logger.debug("已删除错题 id=%s", problem_id)
        return ok

    def count(self, subject: Subject | None = None) -> int:
        with self._lock:
            if subject is None:
                row = self._conn.execute("SELECT COUNT(*) AS c FROM problems").fetchone()
            else:
                row = self._conn.execute(
                    "SELECT COUNT(*) AS c FROM problems WHERE subject = ?",
                    (subject.value,),
                ).fetchone()
        return row["c"]

    def stats(self) -> dict[str, dict]:
        """各科目统计：数量 + 未导出数 + 收藏数。"""
        with self._lock:
            rows = self._conn.execute(
                "SELECT subject, "
                "COUNT(*) AS total, "
                "SUM(is_exported = 0) AS unexported, "
                "SUM(is_favorite = 1) AS favorites "
                "FROM problems GROUP BY subject"
            ).fetchall()
        return {
            r["subject"]: {
                "total": r["total"],
                "unexported": r["unexported"] or 0,
                "favorites": r["favorites"] or 0,
            }
            for r in rows
        }


def _row_to_problem(row: sqlite3.Row) -> Problem:
    return Problem(
        id=row["id"],
        subject=Subject.from_str(row["subject"]),
        sub_subject=row["sub_subject"],
        knowledge_tags=json.loads(row["knowledge_tags"]),
        latex_content=row["latex_content"],
        error_mark=row["error_mark"] if "error_mark" in row.keys() else None,
        figure_path=row["figure_path"],
        source_image=row["source_image"],
        is_favorite=bool(row["is_favorite"]),
        is_exported=bool(row["is_exported"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )
