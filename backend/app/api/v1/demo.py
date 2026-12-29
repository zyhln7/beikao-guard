"""
三端基础骨架总览与动态脱敏演示接口。

提供最小可验证的真实数据库只读接口，便于启动骨架后直接体验：
1. 考生端：个人五维压力画像快照、近 5 天打卡趋势、可用量表与关爱消息；
2. 咨询师端：预警工单队列（直观演示按考生隐私授权级别动态脱敏姓名、手机号、日记正文与量表作答）；
3. 管理端：群体心理态势聚合统计（严格只返回聚合指标，不包含个体敏感明文）。
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.desensitize import (
    EXAM_TYPE_LABELS,
    PREP_STAGE_LABELS,
    PRIVACY_LEVEL_LABELS,
    TICKET_STATUS_LABELS,
    WARNING_LEVEL_LABELS,
    DataDesensitizer,
)
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import (
    AssessmentRecord,
    DailyCheckin,
    NotificationMessage,
    ResourceItem,
    ScaleInfo,
    SysUser,
    UserStressProfile,
    WarningTicket,
)
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/demo", tags=["三端骨架总览与脱敏演示"])


@router.get("/student/overview", summary="考生端工作台概览（五维雷达图与打卡趋势）")
async def student_overview(
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取当前登录考生的最新压力画像快照、历史趋势、量表列表与未读关爱消息。"""
    profile_stmt = (
        select(UserStressProfile)
        .where(UserStressProfile.user_id == current_user.id, UserStressProfile.is_deleted == 0)
        .order_by(desc(UserStressProfile.snapshot_date))
        .limit(1)
    )
    latest_profile = (await db.execute(profile_stmt)).scalar_one_or_none()

    checkin_stmt = (
        select(DailyCheckin)
        .where(DailyCheckin.user_id == current_user.id, DailyCheckin.is_deleted == 0)
        .order_by(desc(DailyCheckin.checkin_date))
        .limit(7)
    )
    checkins = list(reversed((await db.execute(checkin_stmt)).scalars().all()))

    scales_stmt = (
        select(ScaleInfo)
        .where(ScaleInfo.is_enabled == 1, ScaleInfo.is_deleted == 0)
        .order_by(ScaleInfo.sort_order)
    )
    scales = (await db.execute(scales_stmt)).scalars().all()

    msg_stmt = (
        select(NotificationMessage)
        .where(NotificationMessage.user_id == current_user.id, NotificationMessage.is_deleted == 0)
        .order_by(desc(NotificationMessage.created_at))
        .limit(5)
    )
    messages = (await db.execute(msg_stmt)).scalars().all()

    profile_data = None
    if latest_profile:
        profile_data = {
            "snapshot_date": str(latest_profile.snapshot_date),
            "dimensions": [
                {"name": "学业负荷", "value": float(latest_profile.dim_academic_load)},
                {"name": "时间焦虑", "value": float(latest_profile.dim_time_anxiety)},
                {"name": "自我效能", "value": float(latest_profile.dim_self_efficacy)},
                {"name": "躯体症状", "value": float(latest_profile.dim_somatic_symptom)},
                {"name": "社会支持", "value": float(latest_profile.dim_social_support)},
            ],
            "overall_score": float(latest_profile.overall_score),
            "warning_level": latest_profile.warning_level,
            "warning_label": WARNING_LEVEL_LABELS.get(latest_profile.warning_level, "未知"),
            "matched_tags": latest_profile.matched_tags_json or [],
            "summary_note": latest_profile.summary_note or "",
        }

    return ok(
        data={
            "profile": profile_data,
            "checkin_trend": [
                {
                    "date": str(item.checkin_date),
                    "stress_score": item.stress_score,
                    "energy_score": item.energy_score,
                    "mood_tag": item.mood_tag,
                    "trigger_event": item.trigger_event or "",
                }
                for item in checkins
            ],
            "scales": [
                {
                    "id": s.id,
                    "scale_code": s.scale_code,
                    "scale_name": s.scale_name,
                    "question_count": s.question_count,
                    "estimate_minutes": s.estimate_minutes,
                }
                for s in scales
            ],
            "messages": [
                {
                    "id": m.id,
                    "title": m.title,
                    "content": m.content,
                    "msg_type": m.msg_type,
                    "is_read": bool(m.is_read),
                }
                for m in messages
            ],
        },
        message="考生工作台数据获取成功",
    )


@router.get("/counselor/tickets", summary="咨询师端预警工单列表（演示动态脱敏）")
async def counselor_tickets(
    request: Request,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    查询预警工单并联动考生隐私授权级别实施字段级动态脱敏。

    - 姓名与手机号始终按规则脱敏展示；
    - 心情日记与量表作答明细仅在满足授权条件且为责任咨询师时解封。
    """
    ticket_stmt = (
        select(WarningTicket)
        .where(WarningTicket.is_deleted == 0)
        .order_by(desc(WarningTicket.warning_level), desc(WarningTicket.priority), desc(WarningTicket.created_at))
    )
    tickets = (await db.execute(ticket_stmt)).scalars().all()

    items = []
    for ticket in tickets:
        student = (
            await db.execute(select(SysUser).where(SysUser.id == ticket.student_id))
        ).scalar_one_or_none()
        if student is None:
            continue

        latest_checkin = (
            await db.execute(
                select(DailyCheckin)
                .where(DailyCheckin.user_id == student.id, DailyCheckin.is_deleted == 0)
                .order_by(desc(DailyCheckin.checkin_date))
                .limit(1)
            )
        ).scalar_one_or_none()

        latest_assessment = (
            await db.execute(
                select(AssessmentRecord)
                .where(AssessmentRecord.user_id == student.id, AssessmentRecord.is_deleted == 0)
                .order_by(desc(AssessmentRecord.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()

        is_assigned = ticket.counselor_id == current_user.id
        diary_display = DataDesensitizer.mask_diary_text(
            text=latest_checkin.mood_diary if latest_checkin else None,
            viewer_role=current_user.role_code,
            privacy_level=student.privacy_level,
            warning_level=ticket.warning_level,
            is_owner=False,
            is_assigned_counselor=is_assigned,
        )
        answers_display = DataDesensitizer.mask_assessment_answers(
            answers=latest_assessment.answers_json if latest_assessment else None,
            viewer_role=current_user.role_code,
            privacy_level=student.privacy_level,
            warning_level=ticket.warning_level,
            is_owner=False,
            is_assigned_counselor=is_assigned,
        )

        items.append(
            {
                "id": ticket.id,
                "ticket_no": ticket.ticket_no,
                "student_name_masked": DataDesensitizer.mask_real_name(student.real_name),
                "student_phone_masked": DataDesensitizer.mask_phone(student.phone),
                "exam_type_label": EXAM_TYPE_LABELS.get(student.exam_type or "", "未设置"),
                "prep_stage_label": PREP_STAGE_LABELS.get(student.prep_stage or "", "未设置"),
                "privacy_level": student.privacy_level,
                "privacy_level_label": PRIVACY_LEVEL_LABELS.get(student.privacy_level, "未知"),
                "warning_level": ticket.warning_level,
                "warning_label": WARNING_LEVEL_LABELS.get(ticket.warning_level, "未知"),
                "status": ticket.status,
                "status_label": TICKET_STATUS_LABELS.get(ticket.status, "未知"),
                "trigger_source": ticket.trigger_source,
                "trigger_reason": ticket.trigger_reason,
                "trigger_score": float(ticket.trigger_score) if ticket.trigger_score is not None else None,
                "is_assigned_to_me": is_assigned,
                "diary_preview": diary_display,
                "assessment_scale": latest_assessment.scale_code if latest_assessment else None,
                "assessment_score": latest_assessment.total_score if latest_assessment else None,
                "assessment_answers_view": answers_display,
            }
        )

    await write_audit_log(
        db,
        module_name="隐私脱敏",
        action_type="view_warning_tickets",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_ticket",
        target_id="list",
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"returned_count": len(items)},
        is_high_risk=True,
    )

    return ok(data={"items": items, "total": len(items)}, message="预警工单查询成功（已执行隐私动态脱敏）")


@router.get("/admin/overview", summary="管理端群体心理态势聚合看板数据")
async def admin_overview(
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    输出群体脱敏聚合态势统计（绝不包含个体姓名、手机号或日记明细）。
    """
    total_students = (
        await db.execute(
            select(func.count(SysUser.id)).where(
                SysUser.role_code == "student", SysUser.is_deleted == 0
            )
        )
    ).scalar_one()

    total_tickets = (
        await db.execute(select(func.count(WarningTicket.id)).where(WarningTicket.is_deleted == 0))
    ).scalar_one()

    total_scales = (
        await db.execute(
            select(func.count(ScaleInfo.id)).where(ScaleInfo.is_enabled == 1, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one()

    total_resources = (
        await db.execute(
            select(func.count(ResourceItem.id)).where(
                ResourceItem.is_published == 1, ResourceItem.is_deleted == 0
            )
        )
    ).scalar_one()

    # 统计每位考生最新画像的预警等级分布
    subq = (
        select(
            UserStressProfile.user_id,
            func.max(UserStressProfile.snapshot_date).label("max_date"),
        )
        .where(UserStressProfile.is_deleted == 0)
        .group_by(UserStressProfile.user_id)
        .subquery()
    )
    latest_profiles = (
        await db.execute(
            select(UserStressProfile, SysUser.exam_type)
            .join(
                subq,
                (UserStressProfile.user_id == subq.c.user_id)
                & (UserStressProfile.snapshot_date == subq.c.max_date),
            )
            .join(SysUser, SysUser.id == UserStressProfile.user_id)
        )
    ).all()

    level_counts = {0: 0, 1: 0, 2: 0, 3: 0}
    exam_scores: dict[str, list[float]] = {"civil_service": [], "postgraduate": []}

    for profile, exam_type in latest_profiles:
        level_counts[profile.warning_level] = level_counts.get(profile.warning_level, 0) + 1
        if exam_type in exam_scores:
            exam_scores[exam_type].append(float(profile.overall_score))

    def avg_score(values: list[float]) -> float:
        return round(sum(values) / len(values), 1) if values else 0.0

    # 统计工单状态占比
    closed_tickets = (
        await db.execute(
            select(func.count(WarningTicket.id)).where(
                WarningTicket.is_deleted == 0,
                WarningTicket.status.in_([4, 5, 6]),
            )
        )
    ).scalar_one()
    handle_rate = round((closed_tickets / total_tickets) * 100, 1) if total_tickets else 0.0

    return ok(
        data={
            "kpi": {
                "total_students": total_students,
                "total_tickets": total_tickets,
                "total_scales": total_scales,
                "total_resources": total_resources,
                "ticket_handle_rate": handle_rate,
            },
            "warning_distribution": [
                {"level": lvl, "name": WARNING_LEVEL_LABELS[lvl], "value": level_counts[lvl]}
                for lvl in (0, 1, 2, 3)
            ],
            "exam_comparison": [
                {
                    "exam_type": "civil_service",
                    "name": "考公群体",
                    "count": len(exam_scores["civil_service"]),
                    "avg_stress_score": avg_score(exam_scores["civil_service"]),
                },
                {
                    "exam_type": "postgraduate",
                    "name": "考研群体",
                    "count": len(exam_scores["postgraduate"]),
                    "avg_stress_score": avg_score(exam_scores["postgraduate"]),
                },
            ],
            "privacy_notice": "态势看板仅输出群体聚合统计指标，不包含任何个体姓名、联系方式或隐私日记原文。",
        },
        message="群体心理态势聚合数据获取成功",
    )
