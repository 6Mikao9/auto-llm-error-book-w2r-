"""错题库侧栏：按科目分组的错题列表树。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from ..core.models import Problem, Subject
from ..core.storage import ProblemStore


class ProblemTree(QTreeWidget):
    """左侧栏：科目分组 + 错题列表，支持选择切换。"""

    problem_selected = Signal(str)
    count_changed = Signal()

    def __init__(self, store: ProblemStore):
        super().__init__()
        self.store = store
        self.setHeaderHidden(True)
        self.setColumnCount(1)
        self._subject_nodes: dict[str, QTreeWidgetItem] = {}
        self._problem_items: dict[str, QTreeWidgetItem] = {}
        self.itemClicked.connect(self._on_clicked)
        self.reload()

    def reload(self) -> None:
        self.clear()
        self._subject_nodes.clear()
        self._problem_items.clear()

        for subj in Subject:
            node = QTreeWidgetItem([f"{subj.value}"])
            node.setData(0, Qt.UserRole, "subject")
            font = node.font(0)
            font.setBold(True)
            node.setFont(0, font)
            self.addTopLevelItem(node)
            self._subject_nodes[subj.value] = node

        problems = self.store.list(limit=10000)
        for p in problems:
            parent = self._subject_nodes.get(p.subject.value)
            if parent is None:
                parent = self._subject_nodes[Subject.OTHER.value]
            sub = f"/{p.sub_subject}" if p.sub_subject else ""
            star = "★ " if p.is_favorite else ""
            preview = p.latex_content.replace("\n", " ").strip()[:24]
            label = f"{star}{p.created_at:%m-%d} {sub} {preview}..."
            item = QTreeWidgetItem(parent, [label])
            item.setData(0, Qt.UserRole, "problem")
            item.setData(0, Qt.UserRole + 1, p.id)
            # 已导出的用灰色标识
            if p.is_exported:
                for col in range(item.columnCount()):
                    item.setForeground(col, QColor("#999"))
            self._problem_items[p.id] = item

        for subj in Subject:
            node = self._subject_nodes[subj.value]
            cnt = node.childCount()
            node.setText(0, f"{subj.value} ({cnt})")
            if cnt > 0:
                node.setExpanded(True)
        self.count_changed.emit()

    def _on_clicked(self, item: QTreeWidgetItem) -> None:
        kind = item.data(0, Qt.UserRole)
        if kind == "problem":
            pid = item.data(0, Qt.UserRole + 1)
            if pid:
                self.problem_selected.emit(pid)

    def select_problem(self, problem_id: str) -> None:
        item = self._problem_items.get(problem_id)
        if item:
            self.setCurrentItem(item)
            self.problem_selected.emit(problem_id)
