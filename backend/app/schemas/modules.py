"""量表题库管理、在线测评、每日打卡与作息数据接入 Pydantic v2 数据模型。"""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

# 维度与分类合法枚举
SCALE_CATEGORIES = Literal["stress", "anxiety", "depression"]
DIMENSION_CODES = Literal["load", "time", "efficacy", "soma", "support"]


class ScaleOptionItem(BaseModel):
    """量表题目单个选项及分值定义。"""

    label: str = Field(..., min_length=1, max_length=64, description="选项中文文案")
    score: int = Field(..., ge=0, le=20, description="选项对应原始分值")


class ScaleCreateRequest(BaseModel):
    """新增心理量表请求体。"""

    scale_code: str = Field(..., min_length=2, max_length=32, description="量表编码（如 PSS-10）")
    scale_name: str = Field(..., min_length=2, max_length=100, description="量表中文名称")
    version: str = Field(default="1.0", min_length=1, max_length=20, description="量表版本号")
    category: SCALE_CATEGORIES = Field(..., description="量表分类：stress/anxiety/depression")
    description: str | None = Field(default=None, max_length=500, description="量表简介与指导语")
    estimate_minutes: int = Field(default=3, ge=1, le=60, description="预计完成耗时（分钟）")
    sort_order: int = Field(default=10, ge=0, le=999, description="展示排序值")


class ScaleUpdateRequest(BaseModel):
    """修改心理量表基础信息请求体。"""

    scale_name: str = Field(..., min_length=2, max_length=100, description="量表中文名称")
    version: str = Field(..., min_length=1, max_length=20, description="量表版本号")
    category: SCALE_CATEGORIES = Field(..., description="量表分类")
    description: str | None = Field(default=None, max_length=500, description="量表简介与指导语")
    estimate_minutes: int = Field(default=3, ge=1, le=60, description="预计耗时（分钟）")
    sort_order: int = Field(default=10, ge=0, le=999, description="展示排序值")


class ScaleStatusRequest(BaseModel):
    """量表启停状态切换请求体。"""

    is_enabled: Literal[0, 1] = Field(..., description="启用状态：0-停用，1-启用")


class ScaleCloneRequest(BaseModel):
    """复制量表新版本请求体。"""

    new_version: str | None = Field(default=None, max_length=20, description="新版本号（留空则自动递增）")
    new_name: str | None = Field(default=None, max_length=100, description="新量表名称（留空则沿用原名）")


class QuestionSaveRequest(BaseModel):
    """新增或更新量表题目请求体。"""

    question_no: int = Field(..., ge=1, le=200, description="题号（从1开始）")
    content: str = Field(..., min_length=2, max_length=500, description="题目中文题干")
    dimension: DIMENSION_CODES = Field(default="load", description="映射压力画像维度编码")
    options: list[ScaleOptionItem] = Field(..., min_length=2, max_length=10, description="选项与分值列表")
    is_reverse: Literal[0, 1] = Field(default=0, description="是否反向计分：0-否，1-是")
    is_crisis_item: Literal[0, 1] = Field(default=0, description="是否危机筛查项：0-否，1-是")
    crisis_threshold: int | None = Field(default=None, ge=0, le=20, description="危机触发分值阈值")

    @model_validator(mode="after")
    def validate_crisis_threshold(self) -> "QuestionSaveRequest":
        """当勾选危机筛查项时，必须指定有效阈值。"""
        if self.is_crisis_item == 1 and self.crisis_threshold is None:
            self.crisis_threshold = 1
        if self.is_crisis_item == 0:
            self.crisis_threshold = None
        return self


class NormRuleSaveRequest(BaseModel):
    """新增或更新量表常模解读区间请求体。"""

    level_name: str = Field(..., min_length=2, max_length=64, description="区间等级名称")
    min_score: int = Field(..., ge=0, le=500, description="区间下限（含）")
    max_score: int = Field(..., ge=0, le=500, description="区间上限（含）")
    warning_level: Literal[0, 1, 2, 3] = Field(..., description="预警等级：0-绿，1-黄，2-橙，3-红")
    interpretation: str = Field(..., min_length=2, max_length=500, description="温和客观的解读文案")
    suggestion: str = Field(..., min_length=2, max_length=500, description="调适行动建议")

    @model_validator(mode="after")
    def check_score_range(self) -> "NormRuleSaveRequest":
        if self.max_score < self.min_score:
            raise ValueError("区间上限分值不能小于下限分值")
        return self


class AssessmentSubmitRequest(BaseModel):
    """考生提交心理量表测评请求体。"""

    answers: dict[str, int] = Field(
        ..., description="作答映射字典（键为题号字符串如 '1'，值为所选原始分值）"
    )
    duration_seconds: int = Field(default=0, ge=0, le=7200, description="实际作答耗时（秒）")


class DailyCheckinSaveRequest(BaseModel):
    """每日情绪与压力状态记录请求体（必填：日期/压力分/情绪标签）。"""

    checkin_date: date = Field(..., description="打卡日期")
    stress_score: int = Field(..., ge=1, le=10, description="主观压力评分（1-10分，必填）")
    mood_tag: str = Field(..., min_length=1, max_length=32, description="当日主要情绪标签（必填）")
    energy_score: int = Field(default=5, ge=1, le=10, description="学习动力/精力指数（1-10分，选填）")
    somatic_symptoms: list[str] = Field(default_factory=list, description="躯体化反应多选列表（选填）")
    trigger_event: str | None = Field(default=None, max_length=200, description="压力触发事件简述（选填）")
    mood_diary: str | None = Field(default=None, max_length=2000, description="文字心情日记（选填，敏感脱敏）")


class StudySleepSaveRequest(BaseModel):
    """备考作息与学习/模考数据录入请求体（必填：日期/学习时长/睡眠时长）。"""

    log_date: date = Field(..., description="记录日期")
    study_hours: float = Field(..., ge=0, le=24, description="有效专注学习时长（小时，必填）")
    sleep_hours: float = Field(..., ge=0, le=24, description="当日睡眠时长（小时，必填）")
    bed_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="就寝时间 HH:mm")
    wake_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="起床时间 HH:mm")
    regularity_score: int | None = Field(default=None, ge=0, le=100, description="作息规律度评分（留空则自动估算）")
    mock_subject: str | None = Field(default=None, max_length=64, description="模考科目（选填）")
    mock_score: float | None = Field(default=None, ge=0, le=500, description="模考得分（选填）")
    mock_delta: float | None = Field(default=None, ge=-300, le=300, description="模考分数波动值（留空则自动计算）")
