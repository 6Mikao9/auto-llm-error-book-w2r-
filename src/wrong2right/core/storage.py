"""SQLite 错题存储层：本地单文件数据库，零外部依赖。"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .models import Problem, Subject

_SCHEMA = """
CREATE TABLE IF NOT EXISTS problems (
    id            TEXT PRIMARY KEY,
    subject       TEXT NOT NULL,
    latex_content TEXT NOT NULL,
    figure_path   TEXT,
    source_image  TEXT NOT NULL,
    tags          TEXT NOT NULL DEFAULT '[]',
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_problems_subject ON problems(subject);
CREATE INDEX IF NOT EXISTS idx_problems_created ON problems(created_at);
"""


class ProblemStore:
    """错题库 CRUD。"""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "ProblemStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def add(self, problem: Problem) -> None:
        """新增一道错题。若 id 已存在则忽略。"""
        self._conn.execute(
            "INSERT OR IGNORE INTO problems "
            "(id, subject, latex_content, figure_path, source_image, tags, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                problem.id,
                problem.subject.value,
                problem.latex_content,
                problem.figure_path,
                problem.source_image,
                json.dumps(problem.tags, ensure_ascii=False),
                problem.created_at.isoformat(),
            ),
        )
        self._conn.commit()

    def get(self, problem_id: str) -> Problem | None:
        row = self._conn.execute(
            "SELECT * FROM problems WHERE id = ?", (problem_id,)
        ).fetchone()
        return _row_to_problem(row) if row else None

    def list(
        self, subject: Subject | None = None, limit: int = 100
    ) -> list[Problem]:
        """列出错题，可按科目过滤，按创建时间倒序。"""
        if subject is None:
            rows = self._conn.execute(
                "SELECT * FROM problems ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM problems WHERE subject = ? "
                "ORDER BY created_at DESC LIMIT ?",
                (subject.value, limit),
            ).fetchall()
        return [_row_to_problem(r) for r in rows]

    def list_by_ids(self, ids: list[str]) -> list[Problem]:
        """按 id 列表批量取出（用于组卷）。保持传入顺序。"""
        if not ids:
            return []
        placeholders = ",".join("?" * len(ids))
        rows = self._conn.execute(
            f"SELECT * FROM problems WHERE id IN ({placeholders})", ids
        ).fetchall()
        by_id = {r["id"]: _row_to_problem(r) for r in rows}
        return [by_id[i] for i in ids if i in by_id]

    def update_subject(self, problem_id: str, subject: Subject) -> bool:
        """手动修正科目分类。返回是否命中。"""
        cur = self._conn.execute(
            "UPDATE problems SET subject = ? WHERE id = ?",
            (subject.value, problem_id),
        )
        self._conn.commit()
        return cur.rowcount > 0

    def update(
        self,
        problem_id: str,
        *,
        latex_content: str | None = None,
        subject: Subject | None = None,
        tags: list[str] | None = None,
    ) -> bool:
        """更新错题的 LaTeX 内容/科目/标签（仅更新非 None 字段）。返回是否命中。"""
        sets: list[str] = []
        params: list = []
        if latex_content is not None:
            sets.append("latex_content = ?")
            params.append(latex_content)
        if subject is not None:
            sets.append("subject = ?")
            params.append(subject.value)
        if tags is not None:
            sets.append("tags = ?")
            params.append(json.dumps(tags, ensure_ascii=False))
        if not sets:
            return False
        params.append(problem_id)
        cur = self._conn.execute(
            f"UPDATE problems SET {', '.join(sets)} WHERE id = ?", params
        )
        self._conn.commit()
        return cur.rowcount > 0

    def delete(self, problem_id: str) -> bool:
        cur = self._conn.execute("DELETE FROM problems WHERE id = ?", (problem_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def count(self, subject: Subject | None = None) -> int:
        if subject is None:
            row = self._conn.execute("SELECT COUNT(*) AS c FROM problems").fetchone()
        else:
            row = self._conn.execute(
                "SELECT COUNT(*) AS c FROM problems WHERE subject = ?",
                (subject.value,),
            ).fetchone()
        return row["c"]

    def stats(self) -> dict[str, int]:
        """各科目错题数量统计。"""
        rows = self._conn.execute(
            "SELECT subject, COUNT(*) AS c FROM problems GROUP BY subject"
        ).fetchall()
        return {r["subject"]: r["c"] for r in rows}


def _row_to_problem(row: sqlite3.Row) -> Problem:
    return Problem(
        id=row["id"],
        subject=Subject.from_str(row["subject"]),
        latex_content=row["latex_content"],
        figure_path=row["figure_path"],
        source_image=row["source_image"],
        tags=json.loads(row["tags"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )
