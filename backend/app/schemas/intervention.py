"""预警工单、排班预约、干预跟踪、危机转介、资源课程与消息推送 Pydantic 模型。"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class TicketAssignRequest(BaseModel):
    """工单派发请求体（counselor_id 留空表示自动负载均衡派发）。"""

    counselor_id: int | None = Field(default=None, description="指定咨询师ID（留空则自动派给待办最少者）")


class ScheduleCreateRequest(BaseModel):
    """创建咨询师排班时段请求体。"""

    schedule_date: date = Field(..., description="排班日期")
    start_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="开始时间 HH:mm")
    end_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$", description="结束时间 HH:mm")
    consult_mode: Literal["online", "offline"] = Field(default="online", description="咨询方式")
    location: str | None = Field(default=None, max_length=128, description="咨询室或线上说明")
    max_quota: int = Field(default=1, ge=1, le=20, description="可预约名额上限")
    counselor_id: int | None = Field(default=None, description="管理员代排班时指定咨询师ID")


class ScheduleStatusRequest(BaseModel):
    """排班开关状态请求体。"""

    status: Literal[0, 1] = Field(..., description="状态：0-关闭，1-开放预约")


class AppointmentCreateRequest(BaseModel):
    """考生提交咨询预约请求体。"""

    schedule_id: int = Field(..., description="排班时段ID")
    ticket_id: int | None = Field(default=None, description="关联预警工单ID（可选）")
    student_note: str | None = Field(default=None, max_length=500, description="预约简述（按隐私授权脱敏）")


class AppointmentRescheduleRequest(BaseModel):
    """预约改期请求体。"""

    new_schedule_id: int = Field(..., description="目标新排班时段ID")
    reason: str | None = Field(default=None, max_length=255, description="改期原因说明")


class AppointmentCancelRequest(BaseModel):
    """预约取消请求体。"""

    reason: str | None = Field(default=None, max_length=255, description="取消原因说明")


class InterventionCreateRequest(BaseModel):
    """录入干预过程记录并推进工单闭环请求体。"""

    intervention_mode: Literal["phone", "online", "offline", "followup"] = Field(
        ..., description="干预方式"
    )
    summary: str = Field(..., min_length=4, max_length=1000, description="结构化干预过程摘要")
    reassess_level: Literal[0, 1, 2, 3] = Field(..., description="再评估预警等级")
    conclusion: Literal["continue", "downgrade", "close", "refer"] = Field(
        ..., description="阶段性结论：continue-继续干预，downgrade-评估降级，close-结案，refer-转介"
    )
    next_followup_at: datetime | None = Field(default=None, description="下次回访计划时间")


class CrisisReportRequest(BaseModel):
    """一键高危危机上报请求体。"""

    crisis_level: Literal[2, 3] = Field(default=3, description="危机等级：2-中高度升级，3-高危紧急")
    reason_detail: str = Field(..., min_length=5, max_length=1000, description="危机研判与上报原因")
    emergency_contact_notified: Literal[0, 1] = Field(default=0, description="是否已通知紧急联系人")
    referral_target: str | None = Field(default=None, max_length=200, description="拟转介机构")
    coordination_note: str | None = Field(default=None, max_length=1000, description="协同处置备注")


class CrisisUpdateRequest(BaseModel):
    """更新危机转介协同处置状态请求体。"""

    referral_status: Literal[0, 1, 2, 3] = Field(
        ..., description="状态：0-待审核，1-协同处置中，2-已完成转介，3-已解除危机"
    )
    emergency_contact_notified: Literal[0, 1] = Field(default=0, description="紧急联系人通知状态")
    referral_target: str | None = Field(default=None, max_length=200, description="转介目标单位")
    coordination_note: str | None = Field(default=None, max_length=1000, description="协同处置记录")


class ResourceSaveRequest(BaseModel):
    """管理端新增或编辑调适资源/课程/热线请求体。"""

    title: str = Field(..., min_length=2, max_length=150, description="资源标题")
    resource_type: Literal["audio", "article", "exercise", "hotline"] = Field(..., description="资源类型")
    category: str = Field(..., min_length=2, max_length=64, description="分类名称")
    summary: str | None = Field(default=None, max_length=500, description="简介")
    content: str | None = Field(default=None, max_length=5000, description="图文正文或步骤说明")
    media_url: str | None = Field(default=None, max_length=255, description="音频或外链地址")
    duration_minutes: int = Field(default=5, ge=0, le=180, description="建议时长（分钟）")
    bind_tags: list[str] = Field(default_factory=list, description="绑定的画像标签编码列表")
    is_published: Literal[0, 1] = Field(default=1, description="上下架状态")


class ResourcePracticeRequest(BaseModel):
    """考生放松练习打卡请求体。"""

    completed_minutes: int = Field(default=5, ge=1, le=180, description="实际完成时长（分钟）")
    mood_after_score: int | None = Field(default=None, ge=1, le=10, description="练习后舒缓感受评分 1-10")
    note: str | None = Field(default=None, max_length=255, description="练习心得备注")


class AdminPushMessageRequest(BaseModel):
    """管理端按标签或角色精准推送疏导消息请求体。"""

    target_scope: Literal["all_students", "by_tag", "warning_students"] = Field(
        ..., description="推送范围"
    )
    tag_name: str | None = Field(default=None, description="目标画像标签名称（by_tag 时必填）")
    title: str = Field(..., min_length=2, max_length=120, description="消息标题")
    content: str = Field(..., min_length=4, max_length=500, description="温和关爱推送正文")
    msg_type: Literal["push_article", "assessment_remind", "warning_care"] = Field(default="push_article")
