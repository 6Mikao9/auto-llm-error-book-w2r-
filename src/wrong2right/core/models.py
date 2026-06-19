"""核心数据模型（适配 11408 考生科目体系）。

层级：科目(Subject) → 子科目(sub_subject) → 知识点标签(knowledge_tags)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Subject(str, Enum):
    """科目分类（11408：数学一 + 408 四件套 + 政治/英语）。

    大模型自动识别，可手动修正。
    """

    MATH = "数学"
    DATA_STRUCTURE = "数据结构"
    COMPUTER_ORGANIZATION = "计算机组成原理"
    OPERATING_SYSTEM = "操作系统"
    COMPUTER_NETWORK = "计算机网络"
    POLITICS = "政治"
    ENGLISH = "英语"
    OTHER = "其他"

    @classmethod
    def from_str(cls, value: str) -> "Subject":
        """容错地从字符串构造科目，未匹配则归为其他。"""
        for s in cls:
            if s.value == value or s.name == value:
                return s
        return cls.OTHER


# 各科目的合法子科目（供大模型参考/校验，子科目也可自由扩展）
SUBJECTS_SUB: dict[Subject, list[str]] = {
    Subject.MATH: ["高等数学", "线性代数", "概率论与数理统计"],
    Subject.DATA_STRUCTURE: ["线性表", "栈与队列", "树与二叉树", "图", "查找", "排序", "字符串"],
    Subject.COMPUTER_ORGANIZATION: [
        "计算机系统概论", "数据的表示和运算", "存储器层次结构",
        "指令系统", "中央处理器(CPU)", "总线", "输入输出系统",
    ],
    Subject.OPERATING_SYSTEM: [
        "操作系统概述", "进程与线程管理", "内存管理", "文件管理", "输入输出管理",
    ],
    Subject.COMPUTER_NETWORK: [
        "物理层", "数据链路层", "网络层", "传输层", "应用层",
    ],
    Subject.POLITICS: [],
    Subject.ENGLISH: [],
    Subject.OTHER: [],
}


def sub_subjects_of(subject: Subject) -> list[str]:
    """返回某科目的合法子科目列表。"""
    return SUBJECTS_SUB.get(subject, [])


class ExtractionResult(BaseModel):
    """多模态大模型单次提取的结构化结果。"""

    subject: Subject
    sub_subject: str | None = Field(
        default=None, description="子科目，如概率论与数理统计/图/内存管理等"
    )
    knowledge_tags: list[str] = Field(
        default_factory=list, description="具体知识点标签，可动态增加"
    )
    latex_content: str = Field(description="题目完整文字与公式的 LaTeX 代码")
    has_figure: bool = False
    figure_bbox: list[float] | None = Field(
        default=None,
        description="配图边界框 [x1,y1,x2,y2]，归一化到 [0,1000]",
    )


class Problem(BaseModel):
    """一道错题的完整记录。"""

    id: str
    subject: Subject
    sub_subject: str | None = None
    knowledge_tags: list[str] = Field(default_factory=list)
    latex_content: str
    figure_path: str | None = None
    source_image: str
    is_favorite: bool = False
    is_exported: bool = False
    created_at: datetime = Field(default_factory=datetime.now)
