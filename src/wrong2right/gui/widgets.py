"""错题库侧栏：按科目分组的错题列表树。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from ..core.models import Problem, Subject
from ..core.storage import ProblemStore


class ProblemTree(QTreeWidget):
    """左侧栏：科目分组 + 错题列表，支持选择切换。"""

    problem_selected = Signal(str)   # 选中错题时发出 problem_id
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
        """从数据库重新加载并构建树。"""
        self.clear()
        self._subject_nodes.clear()
        self._problem_items.clear()

        # 建立各科目分组节点（即使为空也显示）
        for subj in Subject:
            node = QTreeWidgetItem([f"{subj.value}"])
            node.setData(0, Qt.UserRole, "subject")
            font = node.font(0)
            font.setBold(True)
            node.setFont(0, font)
            self.addTopLevelItem(node)
            self._subject_nodes[subj.value] = node

        # 加载错题
        problems = self.store.list(limit=10000)
        for p in problems:
            parent = self._subject_nodes.get(p.subject.value)
            if parent is None:
                parent = self._subject_nodes[Subject.MAJOR_COURSE.value]
            preview = p.latex_content.replace("\n", " ").strip()[:30]
            label = f"{p.created_at:%m-%d}  {preview}..." if preview else p.id
            item = QTreeWidgetItem(parent, [label])
            item.setData(0, Qt.UserRole, "problem")
            item.setData(0, Qt.UserRole + 1, p.id)
            self._problem_items[p.id] = item

        # 展开有内容的分组，更新计数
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
        """程序化选中某道错题。"""
        item = self._problem_items.get(problem_id)
        if item:
            self.setCurrentItem(item)
            self.problem_selected.emit(problem_id)
