"""
核心数据库 ORM 实体映射模块。

表名与字段名严格对齐 `docs/database.sql`，均包含中文说明注释与审计基础字段。
当前骨架映射覆盖鉴权、量表测评、打卡画像、预警工单、资源与审计等核心业务表。
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

# SQLite 仅支持 INTEGER PRIMARY KEY AUTOINCREMENT，使用 with_variant 实现双库主键自增兼容
PKInt = BigInteger().with_variant(Integer, "sqlite")


class AuditMixin:
    """业务表统一审计基础字段混入类。"""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
    is_deleted: Mapped[int] = mapped_column(
        SmallInteger, default=0, comment="逻辑删除标记：0-未删除，1-已删除"
    )


class SysUser(Base, AuditMixin):
    """系统用户基础信息表（考生、心理咨询师、系统管理员）。"""

    __tablename__ = "sys_user"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="登录账号")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="密码单向加盐哈希值")
    real_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="真实姓名（展示需脱敏）")
    nickname: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="展示昵称")
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="手机号（展示保留前3后4）")
    email: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="电子邮箱")
    gender: Mapped[int] = mapped_column(SmallInteger, default=0, comment="性别：0-保密，1-男，2-女")
    role_code: Mapped[str] = mapped_column(
        String(32), default="student", comment="主角色编码：student/counselor/admin"
    )
    exam_type: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="考试类型：civil_service-考公，postgraduate-考研"
    )
    prep_stage: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="备考阶段：early-早期准备，mid-中期复习，sprint-考前冲刺"
    )
    target_exam_date: Mapped[date | None] = mapped_column(Date, nullable=True, comment="目标考试日期")
    privacy_level: Mapped[int] = mapped_column(
        SmallInteger, default=1, comment="隐私授权等级：0-私密，1-预警触发可见，2-完全授权"
    )
    emergency_contact_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="紧急联系人姓名")
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="紧急联系人电话")
    title_specialty: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="职称或擅长方向")
    status: Mapped[int] = mapped_column(SmallInteger, default=1, comment="账号状态：0-禁用，1-正常")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="最近登录时间")


class ScaleInfo(Base, AuditMixin):
    """心理测评量表主表。"""

    __tablename__ = "scale_info"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    scale_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="量表编码")
    scale_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="量表中文名称")
    version: Mapped[str] = mapped_column(String(20), default="1.0", comment="量表版本号")
    category: Mapped[str] = mapped_column(String(32), nullable=False, comment="量表分类")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="量表简介与指导语")
    question_count: Mapped[int] = mapped_column(Integer, default=0, comment="题目总数")
    min_score: Mapped[int] = mapped_column(Integer, default=0, comment="最低总分")
    max_score: Mapped[int] = mapped_column(Integer, default=0, comment="最高总分")
    estimate_minutes: Mapped[int] = mapped_column(Integer, default=3, comment="预计完成耗时（分钟）")
    is_enabled: Mapped[int] = mapped_column(SmallInteger, default=1, comment="启用状态：0-停用，1-启用")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="排序值")


class AssessmentRecord(Base, AuditMixin):
    """考生心理量表测评记录表。"""

    __tablename__ = "assessment_record"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="考生用户ID")
    scale_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="量表ID")
    scale_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="量表编码快照")
    answers_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, comment="作答明细 JSON")
    total_score: Mapped[int] = mapped_column(Integer, default=0, comment="量表总分")
    dimension_scores_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, comment="维度分 JSON")
    level_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="常模区间名称")
    warning_level: Mapped[int] = mapped_column(SmallInteger, default=0, comment="预警等级：0-绿，1-黄，2-橙，3-红")
    crisis_triggered: Mapped[int] = mapped_column(SmallInteger, default=0, comment="是否命中危机项：0-否，1-是")
    report_summary: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="报告摘要")
    advice_text: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="调适建议")
    duration_seconds: Mapped[int | None] = mapped_column(Integer, default=0, comment="耗时（秒）")


class DailyCheckin(Base, AuditMixin):
    """考生每日情绪与压力自评打卡表。"""

    __tablename__ = "daily_checkin"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="考生用户ID")
    checkin_date: Mapped[date] = mapped_column(Date, nullable=False, comment="打卡日期")
    stress_score: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="主观压力评分（1-10）")
    mood_tag: Mapped[str] = mapped_column(String(32), nullable=False, comment="主要情绪标签")
    energy_score: Mapped[int] = mapped_column(SmallInteger, default=5, comment="学习动力指数（1-10）")
    somatic_symptoms_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True, comment="躯体化反应 JSON")
    trigger_event: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="主要触发事件")
    mood_diary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="文字心情日记（敏感脱敏字段）")


class UserStressProfile(Base, AuditMixin):
    """考生五维压力画像快照表。"""

    __tablename__ = "user_stress_profile"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="考生用户ID")
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, comment="快照日期")
    dim_academic_load: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="学业负荷维度分")
    dim_time_anxiety: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="时间焦虑维度分")
    dim_self_efficacy: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="自我效能维度分")
    dim_somatic_symptom: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="躯体症状维度分")
    dim_social_support: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="社会支持维度分")
    overall_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="综合压力指数")
    warning_level: Mapped[int] = mapped_column(SmallInteger, default=0, comment="预警等级：0-绿，1-黄，2-橙，3-红")
    matched_tags_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True, comment="命中画像标签 JSON")
    summary_note: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="画像解读摘要")


class WarningTicket(Base, AuditMixin):
    """心理预警工单主表。"""

    __tablename__ = "warning_ticket"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    ticket_no: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, comment="工单唯一编号")
    student_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="触发预警考生ID")
    counselor_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="责任心理咨询师ID")
    warning_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="预警等级：0-绿，1-黄，2-橙，3-红")
    trigger_source: Mapped[str] = mapped_column(String(64), nullable=False, comment="触发来源")
    trigger_reason: Mapped[str] = mapped_column(String(500), nullable=False, comment="触发原因说明")
    trigger_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, comment="触发分值")
    status: Mapped[int] = mapped_column(
        SmallInteger, default=0, comment="工单状态：0-待派发，1-待认领，2-干预中，3-待回访，4-已降级，5-已结案，6-已转介"
    )
    priority: Mapped[int] = mapped_column(SmallInteger, default=2, comment="优先级：1-普通，2-关注，3-优先，4-紧急")
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="建议响应截止时间")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="结案或转介时间")


class ResourceItem(Base, AuditMixin):
    """干预资源与自助调适课程表。"""

    __tablename__ = "resource_item"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    title: Mapped[str] = mapped_column(String(150), nullable=False, comment="资源标题")
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="资源类型")
    category: Mapped[str] = mapped_column(String(64), nullable=False, comment="资源分类")
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="内容简介")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="图文正文或练习步骤指导")
    media_url: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="媒体或外部链接")
    duration_minutes: Mapped[int | None] = mapped_column(Integer, default=0, comment="建议练习时长（分钟）")
    bind_tags_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True, comment="绑定画像标签编码 JSON")
    is_published: Mapped[int] = mapped_column(SmallInteger, default=1, comment="是否上架：0-否，1-是")
    view_count: Mapped[int] = mapped_column(Integer, default=0, comment="使用次数")


class ScaleQuestion(Base, AuditMixin):
    """心理量表题目与选项计分配置表。"""

    __tablename__ = "scale_question"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    scale_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="所属量表ID")
    question_no: Mapped[int] = mapped_column(Integer, nullable=False, comment="题号（从1开始）")
    content: Mapped[str] = mapped_column(String(500), nullable=False, comment="题目中文题干")
    dimension: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="映射维度：load/time/efficacy/soma/support"
    )
    options_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, comment="选项与分值列表 JSON"
    )
    is_reverse: Mapped[int] = mapped_column(SmallInteger, default=0, comment="是否反向计分：0-否，1-是")
    is_crisis_item: Mapped[int] = mapped_column(SmallInteger, default=0, comment="是否危机筛查项：0-否，1-是")
    crisis_threshold: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="危机触发分值阈值")


class ScaleNormRule(Base, AuditMixin):
    """心理量表评分常模区间与解读模板表。"""

    __tablename__ = "scale_norm_rule"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    scale_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="所属量表ID")
    level_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="评分区间名称")
    min_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="区间下限分值（含）")
    max_score: Mapped[int] = mapped_column(Integer, nullable=False, comment="区间上限分值（含）")
    warning_level: Mapped[int] = mapped_column(
        SmallInteger, default=0, comment="映射预警等级：0-绿，1-黄，2-橙，3-红"
    )
    interpretation: Mapped[str] = mapped_column(String(500), nullable=False, comment="温和客观解读文案")
    suggestion: Mapped[str] = mapped_column(String(500), nullable=False, comment="调适建议模板")


class StudySleepLog(Base, AuditMixin):
    """考生备考作息、学习时长与模考成绩数据表。"""

    __tablename__ = "study_sleep_log"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="考生用户ID")
    log_date: Mapped[date] = mapped_column(Date, nullable=False, comment="记录日期")
    study_hours: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=0, comment="有效专注学习时长（小时）")
    sleep_hours: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=0, comment="当日睡眠时长（小时）")
    bed_time: Mapped[str | None] = mapped_column(String(10), nullable=True, comment="就寝时间（HH:mm）")
    wake_time: Mapped[str | None] = mapped_column(String(10), nullable=True, comment="起床时间（HH:mm）")
    regularity_score: Mapped[int] = mapped_column(SmallInteger, default=60, comment="作息规律度评分（0-100）")
    mock_subject: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="模考科目")
    mock_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True, comment="模考得分")
    mock_delta: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True, comment="较上次模考波动值")
    data_source: Mapped[str] = mapped_column(String(20), default="manual", comment="数据来源：manual/import")


class NotificationMessage(Base, AuditMixin):
    """站内消息提醒与预警关爱推送表。"""

    __tablename__ = "notification_message"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="接收用户ID")
    msg_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="消息类型")
    title: Mapped[str] = mapped_column(String(120), nullable=False, comment="消息标题")
    content: Mapped[str] = mapped_column(String(500), nullable=False, comment="消息正文")
    is_read: Mapped[int] = mapped_column(SmallInteger, default=0, comment="已读状态：0-未读，1-已读")
    related_biz_type: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="关联业务类型")
    related_biz_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="关联业务记录ID")


class AuditLog(Base, AuditMixin):
    """系统高敏操作审计日志表。"""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    operator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="操作人ID")
    operator_username: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作人账号快照")
    operator_role: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="操作人角色编码")
    module_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="所属模块")
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="操作动作")
    target_table: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="目标表名")
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="目标记录ID")
    request_path: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="请求路径")
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="客户端IP")
    detail_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, comment="脱敏后操作明细 JSON")
    is_high_risk: Mapped[int] = mapped_column(SmallInteger, default=0, comment="是否高敏操作：0-普通，1-高敏")


class StressTag(Base, AuditMixin):
    """压力画像标签体系字典表。"""

    __tablename__ = "stress_tag"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    tag_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="标签编码")
    tag_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="标签中文名称")
    category: Mapped[str] = mapped_column(String(32), nullable=False, comment="分类：emotion/sleep/cognition/stage")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="标签含义说明")
    rule_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, comment="自动触发规则 JSON")
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=1, comment="权重系数")
    risk_hint_level: Mapped[int] = mapped_column(SmallInteger, default=1, comment="关联风险等级：0-3")
    is_enabled: Mapped[int] = mapped_column(SmallInteger, default=1, comment="启用状态：0-停用，1-启用")


class WarningRule(Base, AuditMixin):
    """动态分级预警阈值与策略配置表。"""

    __tablename__ = "warning_rule"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    rule_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="规则编码")
    rule_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="规则中文名称")
    warning_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="预警等级：0-3")
    score_min: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, comment="指数下限")
    score_max: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=100, comment="指数上限")
    window_days: Mapped[int] = mapped_column(Integer, default=7, comment="滑动窗口天数")
    consecutive_days: Mapped[int] = mapped_column(Integer, default=0, comment="连续异常触发天数")
    is_veto_rule: Mapped[int] = mapped_column(SmallInteger, default=0, comment="是否一票否决：0-否，1-是")
    condition_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True, comment="扩展条件 JSON")
    auto_action: Mapped[str] = mapped_column(String(128), nullable=False, comment="自动响应动作")
    care_message_template: Mapped[str] = mapped_column(String(500), nullable=False, comment="温和关爱提醒文案模板")
    is_enabled: Mapped[int] = mapped_column(SmallInteger, default=1, comment="启用状态：0-停用，1-启用")


class ScoringModelConfig(Base, AuditMixin):
    """五维压力画像评分模型权重与融合参数配置表。"""

    __tablename__ = "scoring_model_config"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    model_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="模型编码")
    model_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="模型名称")
    weight_load: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.25, comment="学业负荷权重")
    weight_time: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.25, comment="时间焦虑权重")
    weight_efficacy: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.20, comment="自我效能权重")
    weight_soma: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.15, comment="躯体症状权重")
    weight_support: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.15, comment="社会支持权重")
    scale_blend_ratio: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.55, comment="量表融合占比")
    behavior_blend_ratio: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=0.45, comment="行为融合占比")
    formula_note: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="公式说明")
    is_active: Mapped[int] = mapped_column(SmallInteger, default=1, comment="是否启用：0-否，1-是")


class CounselorSchedule(Base, AuditMixin):
    """心理咨询师排班可预约时段表。"""

    __tablename__ = "counselor_schedule"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    counselor_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="咨询师ID")
    schedule_date: Mapped[date] = mapped_column(Date, nullable=False, comment="排班日期")
    start_time: Mapped[str] = mapped_column(String(10), nullable=False, comment="开始时间 HH:mm")
    end_time: Mapped[str] = mapped_column(String(10), nullable=False, comment="结束时间 HH:mm")
    consult_mode: Mapped[str] = mapped_column(String(20), default="online", comment="方式：online/offline")
    location: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="咨询地点或线上说明")
    max_quota: Mapped[int] = mapped_column(Integer, default=1, comment="可预约上限")
    booked_count: Mapped[int] = mapped_column(Integer, default=0, comment="已预约人数")
    status: Mapped[int] = mapped_column(SmallInteger, default=1, comment="状态：0-关闭，1-开放，2-已满")


class AppointmentRecord(Base, AuditMixin):
    """心理咨询预约调度记录表。"""

    __tablename__ = "appointment_record"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    student_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="考生ID")
    counselor_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="咨询师ID")
    schedule_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="关联排班ID")
    ticket_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="关联预警工单ID")
    status: Mapped[int] = mapped_column(
        SmallInteger, default=0, comment="状态：0-待确认，1-已确认，2-已完成，3-已改期，4-已取消"
    )
    student_note: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="考生预约简述")
    cancel_reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="取消或改期说明")


class InterventionRecord(Base, AuditMixin):
    """干预过程记录与闭环跟踪表。"""

    __tablename__ = "intervention_record"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    ticket_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="关联工单ID")
    counselor_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="执行咨询师ID")
    intervention_mode: Mapped[str] = mapped_column(String(32), nullable=False, comment="方式：phone/online/offline/followup")
    summary: Mapped[str] = mapped_column(String(1000), nullable=False, comment="结构化干预摘要")
    reassess_level: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="再评估风险等级：0-3")
    conclusion: Mapped[str] = mapped_column(String(32), nullable=False, comment="结论：continue/downgrade/close/refer")
    next_followup_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="下次回访时间")


class CrisisReferral(Base, AuditMixin):
    """高危危机事件上报与转介联动表。"""

    __tablename__ = "crisis_referral"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    ticket_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="关联高危工单ID")
    reporter_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="上报人ID")
    crisis_level: Mapped[int] = mapped_column(SmallInteger, default=3, comment="危机等级：2/3")
    reason_detail: Mapped[str] = mapped_column(String(1000), nullable=False, comment="危机上报原因说明")
    emergency_contact_notified: Mapped[int] = mapped_column(SmallInteger, default=0, comment="是否已通知紧急联系人")
    referral_target: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="转介目标机构")
    referral_status: Mapped[int] = mapped_column(
        SmallInteger, default=0, comment="状态：0-待审核，1-协同处置中，2-已完成转介，3-已解除危机"
    )
    coordination_note: Mapped[str | None] = mapped_column(String(1000), nullable=True, comment="协同处置跟踪记录")


class ResourcePracticeLog(Base, AuditMixin):
    """考生自助放松训练打卡记录表。"""

    __tablename__ = "resource_practice_log"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="考生用户ID")
    resource_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="练习资源ID")
    completed_minutes: Mapped[int] = mapped_column(Integer, default=0, comment="完成时长（分钟）")
    mood_after_score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, comment="练习后舒缓评分 1-10")
    note: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="练习心得备注")


class SysRole(Base, AuditMixin):
    """系统角色定义表。"""

    __tablename__ = "sys_role"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    role_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, comment="角色编码")
    role_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="角色中文名称")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="职责说明")
    status: Mapped[int] = mapped_column(SmallInteger, default=1, comment="状态：0-停用，1-启用")


class SysPermission(Base, AuditMixin):
    """系统权限点表。"""

    __tablename__ = "sys_permission"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    perm_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, comment="权限编码")
    perm_name: Mapped[str] = mapped_column(String(100), nullable=False, comment="权限中文名称")
    module_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="所属模块")
    perm_type: Mapped[str] = mapped_column(String(20), default="api", comment="类型：menu/button/api")
    route_path: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="路径")


class SysUserRole(Base, AuditMixin):
    """用户与角色关联表。"""

    __tablename__ = "sys_user_role"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="用户ID")
    role_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="角色ID")


class SysRolePermission(Base, AuditMixin):
    """角色与权限关联表。"""

    __tablename__ = "sys_role_permission"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True, comment="主键ID")
    role_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="角色ID")
    permission_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="权限ID")
