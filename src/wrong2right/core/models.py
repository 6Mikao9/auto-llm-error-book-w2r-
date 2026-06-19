"""核心数据模型。"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Subject(str, Enum):
    """错题科目分类（大模型自动识别，可手动修正）。"""

    HIGHER_MATH = "高等数学"
    LINEAR_ALGEBRA = "线性代数"
    PROBABILITY = "概率论与数理统计"
    PHYSICS = "大学物理"
    MAJOR_COURSE = "专业课"

    @classmethod
    def from_str(cls, value: str) -> "Subject":
        """容错地从字符串构造科目，未匹配则归为专业课。"""
        for s in cls:
            if s.value == value or s.name == value:
                return s
        return cls.MAJOR_COURSE


class ExtractionResult(BaseModel):
    """多模态大模型单次提取的结构化结果。"""

    subject: Subject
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
    latex_content: str
    figure_path: str | None = None
    source_image: str
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
