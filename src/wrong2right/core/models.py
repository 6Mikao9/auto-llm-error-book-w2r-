"""核心数据模型（适配 11408 考生科目体系）。

层级：科目(Subject) → 子科目(sub_subject) → 知识点标签(knowledge_tags)
408 作为统考科目，其下含数据结构/计算机组成原理/操作系统/计算机网络四门。
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Subject(str, Enum):
    """科目分类（11408：数学一 + 408 + 政治/英语）。

    大模型自动识别，可手动修正。
    """

    MATH = "数学"
    CS408 = "408"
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
    Subject.CS408: ["数据结构", "计算机组成原理", "操作系统", "计算机网络"],
    Subject.POLITICS: [],
    Subject.ENGLISH: [],
    Subject.OTHER: [],
}


def sub_subjects_of(subject: Subject) -> list[str]:
    """返回某科目的合法子科目列表。"""
    return SUBJECTS_SUB.get(subject, [])


class ExtractionResult(BaseModel):
    """多模态大模型单次提取的一道错题结果。"""

    subject: Subject
    sub_subject: str | None = Field(
        default=None, description="子科目，如概率论与数理统计/数据结构/操作系统等"
    )
    knowledge_tags: list[str] = Field(
        default_factory=list, description="具体知识点标签，可动态增加"
    )
    latex_content: str = Field(description="题目完整文字与公式的 LaTeX 代码")
    error_mark: str | None = Field(
        default=None, description="错误标记类型，如红叉/红色圈注/错字批注"
    )
    has_figure: bool = False
    figure_bbox: list[float] | None = Field(
        default=None,
        description="配图边界框 [x1,y1,x2,y2]，归一化到 [0,1000]",
    )


class ExtractionResponse(BaseModel):
    """大模型对一张图片的完整提取结果（可能含多道错题）。"""

    problems: list[ExtractionResult] = Field(default_factory=list)


class Problem(BaseModel):
    """一道错题的完整记录。"""

    id: str
    subject: Subject
    sub_subject: str | None = None
    knowledge_tags: list[str] = Field(default_factory=list)
    latex_content: str
    error_mark: str | None = None
    figure_path: str | None = None
    source_image: str
    is_favorite: bool = False
    is_exported: bool = False
    created_at: datetime = Field(default_factory=datetime.now)
