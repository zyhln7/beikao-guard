"""评分模型配置、预警阈值策略与画像标签体系 Pydantic v2 数据模型。"""

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

TAG_CATEGORIES = Literal["emotion", "sleep", "cognition", "stage"]


class ScoringModelUpdateRequest(BaseModel):
    """更新五维压力画像评分模型权重与融合比请求体。"""

    model_name: str = Field(..., min_length=2, max_length=100, description="评分模型名称")
    weight_load: float = Field(..., ge=0.0, le=1.0, description="学业负荷权重")
    weight_time: float = Field(..., ge=0.0, le=1.0, description="时间焦虑权重")
    weight_efficacy: float = Field(..., ge=0.0, le=1.0, description="自我效能权重")
    weight_soma: float = Field(..., ge=0.0, le=1.0, description="躯体症状权重")
    weight_support: float = Field(..., ge=0.0, le=1.0, description="社会支持权重")
    scale_blend_ratio: float = Field(..., ge=0.0, le=1.0, description="主观量表占比")
    behavior_blend_ratio: float = Field(..., ge=0.0, le=1.0, description="客观行为占比")
    formula_note: str | None = Field(default=None, max_length=500, description="模型计算公式说明")

    @model_validator(mode="after")
    def validate_sum_to_one(self) -> "ScoringModelUpdateRequest":
        """校验五维权重合计与主客观融合比合计均为 1.00。"""
        weight_sum = (
            self.weight_load
            + self.weight_time
            + self.weight_efficacy
            + self.weight_soma
            + self.weight_support
        )
        if abs(weight_sum - 1.0) > 0.01:
            raise ValueError(f"五维权重之和必须等于 1.00（当前为 {weight_sum:.2f}）")
        blend_sum = self.scale_blend_ratio + self.behavior_blend_ratio
        if abs(blend_sum - 1.0) > 0.01:
            raise ValueError(f"主观量表占比与客观行为占比之和必须等于 1.00（当前为 {blend_sum:.2f}）")
        return self


class ScoringSimulateRequest(BaseModel):
    """评分模型在线试算沙盒请求体。"""

    dim_academic_load: float = Field(default=70.0, ge=0, le=100)
    dim_time_anxiety: float = Field(default=70.0, ge=0, le=100)
    dim_self_efficacy: float = Field(default=45.0, ge=0, le=100)
    dim_somatic_symptom: float = Field(default=60.0, ge=0, le=100)
    dim_social_support: float = Field(default=50.0, ge=0, le=100)
    consecutive_rise_days: int = Field(default=0, ge=0, le=14)
    sleep_abnormal_days: int = Field(default=0, ge=0, le=14)
    crisis_triggered: bool = Field(default=False)


class WarningRuleSaveRequest(BaseModel):
    """新增或编辑动态分级预警规则请求体。"""

    rule_code: str = Field(..., min_length=2, max_length=64, description="规则编码")
    rule_name: str = Field(..., min_length=2, max_length=100, description="规则名称")
    warning_level: Literal[0, 1, 2, 3] = Field(..., description="目标预警等级：0-绿/1-黄/2-橙/3-红")
    score_min: float = Field(..., ge=0, le=100, description="压力指数触发下限（含）")
    score_max: float = Field(..., ge=0, le=100, description="压力指数触发上限")
    window_days: int = Field(default=7, ge=1, le=30, description="滑动时间窗口天数")
    consecutive_days: int = Field(default=0, ge=0, le=30, description="连续异常触发天数")
    is_veto_rule: Literal[0, 1] = Field(default=0, description="是否一票否决危机规则")
    condition_json: dict[str, Any] | None = Field(default=None, description="扩展组合条件 JSON")
    auto_action: str = Field(..., min_length=2, max_length=128, description="自动联动响应动作")
    care_message_template: str = Field(..., min_length=2, max_length=500, description="温和关爱提醒文案模板")

    @model_validator(mode="after")
    def validate_range(self) -> "WarningRuleSaveRequest":
        if self.score_max < self.score_min:
            raise ValueError("压力指数上限不能小于下限")
        return self


class EnableStatusRequest(BaseModel):
    """通用启用/停用开关请求体。"""

    is_enabled: Literal[0, 1] = Field(..., description="状态：0-停用，1-启用")


class StressTagSaveRequest(BaseModel):
    """新增或编辑压力画像标签请求体。"""

    tag_code: str = Field(..., min_length=2, max_length=64, description="标签英文编码")
    tag_name: str = Field(..., min_length=2, max_length=64, description="标签中文名称")
    category: TAG_CATEGORIES = Field(..., description="标签分类：emotion/sleep/cognition/stage")
    description: str | None = Field(default=None, max_length=255, description="标签含义说明")
    rule_json: dict[str, Any] | None = Field(default=None, description="标签触发规则 JSON")
    weight: float = Field(default=1.0, ge=0.1, le=5.0, description="在预警模型中的权重系数")
    risk_hint_level: Literal[0, 1, 2, 3] = Field(default=1, description="关联风险提示等级")
