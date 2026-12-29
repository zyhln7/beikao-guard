"""
咨询师/干预端闭环核心接口模块：
1. 预警名单筛选、手动/自动派单与认领；
2. 咨询师排班防重叠管理与考生预约/确认/完成/改期/取消调度；
3. 结构化干预过程记录与闭环状态机跟踪；
4. 高危危机事件一键上报、管理员高敏告警推送与多方协同转介处置。
"""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.core.desensitize import (
    EXAM_TYPE_LABELS,
    PREP_STAGE_LABELS,
    PRIVACY_LEVEL_LABELS,
    TICKET_STATUS_LABELS,
    WARNING_LEVEL_LABELS,
    DataDesensitizer,
)
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import (
    AppointmentRecord,
    AssessmentRecord,
    CounselorSchedule,
    CrisisReferral,
    DailyCheckin,
    InterventionRecord,
    NotificationMessage,
    SysUser,
    WarningTicket,
)
from app.schemas.intervention import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    CrisisReportRequest,
    CrisisUpdateRequest,
    InterventionCreateRequest,
    ScheduleCreateRequest,
    ScheduleStatusRequest,
    TicketAssignRequest,
)
from app.services.audit_service import write_audit_log
from app.services.workflow_service import (
    APPOINTMENT_STATUS_LABELS,
    CONCLUSION_TO_TICKET_STATUS,
    REFERRAL_STATUS_LABELS,
    compute_schedule_status,
    is_time_overlap,
    validate_schedule_time_range,
    validate_ticket_transition,
)

router = APIRouter(tags=["干预闭环-工单、排班预约、干预与危机转介"])

MODE_LABELS: dict[str, str] = {
    "online": "线上咨询",
    "offline": "线下面谈",
    "phone": "电话关爱",
    "followup": "书面回访",
}

CONCLUSION_LABELS: dict[str, str] = {
    "continue": "继续跟进（待回访）",
    "downgrade": "评估降级",
    "close": "结案归档",
    "refer": "转介上报",
}


async def _get_counselor_map(db: AsyncSession) -> dict[int, SysUser]:
    rows = (
        await db.execute(
            select(SysUser).where(SysUser.role_code == "counselor", SysUser.is_deleted == 0)
        )
    ).scalars().all()
    return {c.id: c for c in rows}


# ------------------------------------------------------------------
# 一、预警名单、任务派发与认领
# ------------------------------------------------------------------

@router.get("/counselor/list", summary="获取可用心理咨询师下拉列表")
async def list_counselors(
    _: SysUser = Depends(require_roles("counselor", "admin", "student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """仅返回展示昵称/脱敏姓名与擅长方向，不暴露私人联系方式。"""
    rows = (
        await db.execute(
            select(SysUser)
            .where(SysUser.role_code == "counselor", SysUser.status == 1, SysUser.is_deleted == 0)
            .order_by(asc(SysUser.id))
        )
    ).scalars().all()
    return ok(
        data=[
            {
                "id": c.id,
                "display_name": c.nickname or DataDesensitizer.mask_real_name(c.real_name),
                "title_specialty": c.title_specialty or "心理支持与咨询辅导",
            }
            for c in rows
        ]
    )


@router.get("/counselor/tickets", summary="分页筛选预警工单列表（联动隐私动态脱敏）")
async def query_warning_tickets(
    request: Request,
    warning_level: int | None = Query(default=None),
    status: int | None = Query(default=None),
    only_mine: bool = Query(default=False),
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """按等级/状态/指派关系筛选工单，并严格按考生隐私授权执行字段级动态脱敏。"""
    stmt = select(WarningTicket).where(WarningTicket.is_deleted == 0)
    if warning_level in (0, 1, 2, 3):
        stmt = stmt.where(WarningTicket.warning_level == warning_level)
    if status in (0, 1, 2, 3, 4, 5, 6):
        stmt = stmt.where(WarningTicket.status == status)
    if only_mine and current_user.role_code == "counselor":
        stmt = stmt.where(WarningTicket.counselor_id == current_user.id)
    stmt = stmt.order_by(desc(WarningTicket.warning_level), desc(WarningTicket.priority), desc(WarningTicket.created_at))

    tickets = (await db.execute(stmt)).scalars().all()
    counselor_map = await _get_counselor_map(db)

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
        counselor_obj = counselor_map.get(ticket.counselor_id) if ticket.counselor_id else None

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
                "priority": ticket.priority,
                "counselor_id": ticket.counselor_id,
                "counselor_name": (
                    counselor_obj.nickname or DataDesensitizer.mask_real_name(counselor_obj.real_name)
                    if counselor_obj
                    else "待派发"
                ),
                "trigger_source": ticket.trigger_source,
                "trigger_reason": ticket.trigger_reason,
                "trigger_score": float(ticket.trigger_score) if ticket.trigger_score is not None else None,
                "due_at": ticket.due_at.isoformat() if ticket.due_at else None,
                "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
                "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
                "is_assigned_to_me": is_assigned,
                "diary_preview": DataDesensitizer.mask_diary_text(
                    text=latest_checkin.mood_diary if latest_checkin else None,
                    viewer_role=current_user.role_code,
                    privacy_level=student.privacy_level,
                    warning_level=ticket.warning_level,
                    is_assigned_counselor=is_assigned,
                ),
                "assessment_scale": latest_assessment.scale_code if latest_assessment else None,
                "assessment_score": latest_assessment.total_score if latest_assessment else None,
                "assessment_answers_view": DataDesensitizer.mask_assessment_answers(
                    answers=latest_assessment.answers_json if latest_assessment else None,
                    viewer_role=current_user.role_code,
                    privacy_level=student.privacy_level,
                    warning_level=ticket.warning_level,
                    is_assigned_counselor=is_assigned,
                ),
            }
        )

    await write_audit_log(
        db,
        module_name="预警工单",
        action_type="query_tickets",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_ticket",
        target_id="list",
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"count": len(items), "only_mine": only_mine},
        is_high_risk=True,
    )
    return ok(data={"items": items, "total": len(items)}, message="预警工单查询成功")


@router.post("/counselor/tickets/{ticket_id}/assign", summary="手动或自动负载均衡派发预警工单")
async def assign_ticket(
    ticket_id: int,
    body: TicketAssignRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """管理员将待派发工单指派给指定咨询师，或自动派给当前待办最少者。"""
    ticket = (
        await db.execute(
            select(WarningTicket).where(WarningTicket.id == ticket_id, WarningTicket.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise BusinessException("未找到指定的预警工单", code=404)
    if ticket.status in (5, 6):
        raise BusinessException("已结案或已转介的终态工单不允许重新派发", code=400)

    target_counselor_id = body.counselor_id
    if target_counselor_id is None:
        counselors = (
            await db.execute(
                select(SysUser).where(
                    SysUser.role_code == "counselor", SysUser.status == 1, SysUser.is_deleted == 0
                )
            )
        ).scalars().all()
        if not counselors:
            raise BusinessException("当前暂无可用咨询师账号", code=400)
        # 选择当前未结案工单数最少的咨询师实现均衡派发
        best = None
        best_load = 10**9
        for c in counselors:
            load = int(
                (
                    await db.execute(
                        select(func.count(WarningTicket.id)).where(
                            WarningTicket.counselor_id == c.id,
                            WarningTicket.status.in_([1, 2, 3]),
                            WarningTicket.is_deleted == 0,
                        )
                    )
                ).scalar_one()
            )
            if load < best_load:
                best_load = load
                best = c
        target_counselor_id = best.id

    counselor = (
        await db.execute(
            select(SysUser).where(
                SysUser.id == target_counselor_id,
                SysUser.role_code == "counselor",
                SysUser.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if counselor is None:
        raise BusinessException("目标咨询师不存在", code=404)

    if ticket.status == 0:
        validate_ticket_transition(ticket.status, 1)
        ticket.status = 1
    ticket.counselor_id = counselor.id

    db.add(
        NotificationMessage(
            user_id=counselor.id,
            msg_type="ticket_task",
            title=f"新预警工单待认领：{ticket.ticket_no}",
            content=f"风险等级：{WARNING_LEVEL_LABELS.get(ticket.warning_level, '')}，原因：{ticket.trigger_reason}",
            is_read=0,
            related_biz_type="warning_ticket",
            related_biz_id=ticket.id,
        )
    )
    await db.commit()

    await write_audit_log(
        db,
        module_name="预警工单",
        action_type="assign_ticket",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_ticket",
        target_id=str(ticket.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"counselor_id": counselor.id, "auto": body.counselor_id is None},
        is_high_risk=True,
    )
    return ok(
        message=f"工单已派发给 {counselor.nickname or DataDesensitizer.mask_real_name(counselor.real_name)}"
    )


@router.post("/counselor/tickets/{ticket_id}/claim", summary="咨询师认领预警工单并进入干预中")
async def claim_ticket(
    ticket_id: int,
    request: Request,
    current_user: SysUser = Depends(require_roles("counselor")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """咨询师认领待派发(0)或已指派给自己的待认领(1)工单，状态流转为干预中(2)。"""
    ticket = (
        await db.execute(
            select(WarningTicket).where(WarningTicket.id == ticket_id, WarningTicket.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise BusinessException("未找到指定的预警工单", code=404)
    if ticket.status == 1 and ticket.counselor_id not in (None, current_user.id):
        raise BusinessException("该工单已派发给其他咨询师", code=403)

    validate_ticket_transition(ticket.status, 2)
    ticket.counselor_id = current_user.id
    ticket.status = 2
    await db.commit()

    await write_audit_log(
        db,
        module_name="预警工单",
        action_type="claim_ticket",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_ticket",
        target_id=str(ticket.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"status": 2},
    )
    return ok(message="认领成功，工单已进入「干预中」")


# ------------------------------------------------------------------
# 二、排班管理与预约调度（含严格防重叠与防冲突校验）
# ------------------------------------------------------------------

@router.get("/schedules", summary="查询咨询师排班可预约时段列表")
async def list_schedules(
    counselor_id: int | None = Query(default=None),
    only_open: bool = Query(default=False),
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """考生端查看开放预约时段；咨询师查看本人排班；管理员查看全部排班。"""
    stmt = select(CounselorSchedule).where(CounselorSchedule.is_deleted == 0)
    if current_user.role_code == "counselor" and not only_open:
        stmt = stmt.where(CounselorSchedule.counselor_id == current_user.id)
    elif counselor_id:
        stmt = stmt.where(CounselorSchedule.counselor_id == counselor_id)

    if current_user.role_code == "student" or only_open:
        stmt = stmt.where(CounselorSchedule.status == 1, CounselorSchedule.schedule_date >= date.today())

    rows = (
        await db.execute(
            stmt.order_by(asc(CounselorSchedule.schedule_date), asc(CounselorSchedule.start_time))
        )
    ).scalars().all()
    counselor_map = await _get_counselor_map(db)

    items = []
    for s in rows:
        c = counselor_map.get(s.counselor_id)
        items.append(
            {
                "id": s.id,
                "counselor_id": s.counselor_id,
                "counselor_name": c.nickname or DataDesensitizer.mask_real_name(c.real_name) if c else "咨询师",
                "title_specialty": c.title_specialty if c else "",
                "schedule_date": str(s.schedule_date),
                "start_time": s.start_time,
                "end_time": s.end_time,
                "consult_mode": s.consult_mode,
                "consult_mode_label": MODE_LABELS.get(s.consult_mode, s.consult_mode),
                "location": s.location or "",
                "max_quota": s.max_quota,
                "booked_count": s.booked_count,
                "remaining_quota": max(0, s.max_quota - s.booked_count),
                "status": s.status,
                "status_label": {0: "已关闭", 1: "可预约", 2: "已约满"}.get(s.status, "未知"),
            }
        )
    return ok(data={"items": items, "total": len(items)})


@router.post("/schedules", summary="创建咨询师排班时段（严格校验时间重叠）")
async def create_schedule(
    body: ScheduleCreateRequest,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """同一咨询师在同一天禁止出现重叠排班时段。"""
    validate_schedule_time_range(body.start_time, body.end_time)
    owner_id = (
        body.counselor_id
        if (current_user.role_code == "admin" and body.counselor_id)
        else current_user.id
    )

    same_day = (
        await db.execute(
            select(CounselorSchedule).where(
                CounselorSchedule.counselor_id == owner_id,
                CounselorSchedule.schedule_date == body.schedule_date,
                CounselorSchedule.status != 0,
                CounselorSchedule.is_deleted == 0,
            )
        )
    ).scalars().all()
    for exist in same_day:
        if is_time_overlap(body.start_time, body.end_time, exist.start_time, exist.end_time):
            raise BusinessException(
                f"时段冲突：该日期已存在 {exist.start_time}-{exist.end_time} 的排班",
                code=409,
            )

    sched = CounselorSchedule(
        counselor_id=owner_id,
        schedule_date=body.schedule_date,
        start_time=body.start_time,
        end_time=body.end_time,
        consult_mode=body.consult_mode,
        location=(body.location or "").strip() or ("加密线上语音咨询室" if body.consult_mode == "online" else "心理健康中心"),
        max_quota=body.max_quota,
        booked_count=0,
        status=1,
    )
    db.add(sched)
    await db.commit()
    await db.refresh(sched)
    return ok(data={"id": sched.id}, message="排班时段已创建并开放预约")


@router.patch("/schedules/{schedule_id}/status", summary="开启或关闭排班时段")
async def toggle_schedule_status(
    schedule_id: int,
    body: ScheduleStatusRequest,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    sched = (
        await db.execute(
            select(CounselorSchedule).where(
                CounselorSchedule.id == schedule_id, CounselorSchedule.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if sched is None:
        raise BusinessException("未找到该排班时段", code=404)
    if current_user.role_code == "counselor" and sched.counselor_id != current_user.id:
        raise BusinessException("只能操作本人排班", code=403)

    sched.status = compute_schedule_status(sched.booked_count, sched.max_quota, disabled=(body.status == 0))
    await db.commit()
    return ok(message="排班状态已更新")


@router.delete("/schedules/{schedule_id}", summary="删除无人预约的排班时段")
async def delete_schedule(
    schedule_id: int,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    sched = (
        await db.execute(
            select(CounselorSchedule).where(
                CounselorSchedule.id == schedule_id, CounselorSchedule.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if sched is None:
        raise BusinessException("未找到该排班时段", code=404)
    if current_user.role_code == "counselor" and sched.counselor_id != current_user.id:
        raise BusinessException("只能删除本人排班", code=403)
    if sched.booked_count > 0:
        raise BusinessException("该时段已有考生预约，禁止删除，请先联系改期或关闭", code=409)

    sched.is_deleted = 1
    await db.commit()
    return ok(message="排班时段已删除")


@router.get("/appointments", summary="查询咨询预约列表（按角色与隐私脱敏）")
async def list_appointments(
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(AppointmentRecord).where(AppointmentRecord.is_deleted == 0)
    if current_user.role_code == "student":
        stmt = stmt.where(AppointmentRecord.student_id == current_user.id)
    elif current_user.role_code == "counselor":
        stmt = stmt.where(AppointmentRecord.counselor_id == current_user.id)
    stmt = stmt.order_by(desc(AppointmentRecord.created_at))

    rows = (await db.execute(stmt)).scalars().all()
    counselor_map = await _get_counselor_map(db)
    items = []
    for a in rows:
        sched = (
            await db.execute(select(CounselorSchedule).where(CounselorSchedule.id == a.schedule_id))
        ).scalar_one_or_none()
        stu = (
            await db.execute(select(SysUser).where(SysUser.id == a.student_id))
        ).scalar_one_or_none()
        c = counselor_map.get(a.counselor_id)
        items.append(
            {
                "id": a.id,
                "student_name_masked": DataDesensitizer.mask_real_name(stu.real_name) if stu else "",
                "counselor_id": a.counselor_id,
                "counselor_name": c.nickname or DataDesensitizer.mask_real_name(c.real_name) if c else "咨询师",
                "schedule_id": a.schedule_id,
                "schedule_date": str(sched.schedule_date) if sched else "",
                "time_slot": f"{sched.start_time}-{sched.end_time}" if sched else "",
                "consult_mode_label": MODE_LABELS.get(sched.consult_mode, "") if sched else "",
                "location": sched.location if sched else "",
                "status": a.status,
                "status_label": APPOINTMENT_STATUS_LABELS.get(a.status, "未知"),
                "student_note": (
                    a.student_note
                    if current_user.role_code == "student"
                    else DataDesensitizer.mask_diary_text(
                        a.student_note,
                        viewer_role=current_user.role_code,
                        privacy_level=stu.privacy_level if stu else 0,
                        warning_level=2,
                        is_assigned_counselor=(a.counselor_id == current_user.id),
                    )
                ),
                "cancel_reason": a.cancel_reason or "",
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
        )
    return ok(data={"items": items, "total": len(items)})


@router.post("/appointments", summary="考生提交心理咨询预约（严格防冲突校验）")
async def create_appointment(
    body: AppointmentCreateRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    严格防冲突规则：
    1. 排班须处于开放状态且仍有剩余名额；
    2. 同一时段考生不可重复预约；
    3. 同一天同一考生限约 1 次有效预约（待确认/已确认）。
    """
    sched = (
        await db.execute(
            select(CounselorSchedule).where(
                CounselorSchedule.id == body.schedule_id, CounselorSchedule.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if sched is None or sched.status != 1:
        raise BusinessException("该时段暂不可预约，请选择其他开放时段", code=400)
    if sched.booked_count >= sched.max_quota:
        sched.status = 2
        await db.commit()
        raise BusinessException("该时段名额已约满，请选择其他时间", code=409)

    dup_slot = (
        await db.execute(
            select(AppointmentRecord.id).where(
                AppointmentRecord.student_id == current_user.id,
                AppointmentRecord.schedule_id == sched.id,
                AppointmentRecord.status.in_([0, 1]),
                AppointmentRecord.is_deleted == 0,
            )
        )
    ).first()
    if dup_slot:
        raise BusinessException("您已预约过该时段，请勿重复提交", code=409)

    # 校验同一天同一考生限约 1 次
    same_day_appts = (
        await db.execute(
            select(AppointmentRecord.id)
            .join(CounselorSchedule, CounselorSchedule.id == AppointmentRecord.schedule_id)
            .where(
                AppointmentRecord.student_id == current_user.id,
                CounselorSchedule.schedule_date == sched.schedule_date,
                AppointmentRecord.status.in_([0, 1]),
                AppointmentRecord.is_deleted == 0,
            )
        )
    ).first()
    if same_day_appts:
        raise BusinessException(
            f"您在 {sched.schedule_date} 已有有效预约（每人每日限约 1 次），如需调整请使用改期功能",
            code=409,
        )

    appt = AppointmentRecord(
        student_id=current_user.id,
        counselor_id=sched.counselor_id,
        schedule_id=sched.id,
        ticket_id=body.ticket_id,
        status=0,
        student_note=(body.student_note or "").strip() or None,
    )
    db.add(appt)
    sched.booked_count += 1
    sched.status = compute_schedule_status(sched.booked_count, sched.max_quota)

    db.add(
        NotificationMessage(
            user_id=sched.counselor_id,
            msg_type="appointment",
            title="收到新的咨询预约申请",
            content=f"考生 {DataDesensitizer.mask_real_name(current_user.real_name)} 申请了 {sched.schedule_date} {sched.start_time}-{sched.end_time} 时段。",
            is_read=0,
            related_biz_type="appointment_record",
        )
    )
    await db.commit()
    await db.refresh(appt)
    return ok(data={"id": appt.id}, message="预约申请已提交，请等待咨询师确认")


@router.post("/appointments/{appt_id}/confirm", summary="咨询师确认预约")
async def confirm_appointment(
    appt_id: int,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    appt = (
        await db.execute(
            select(AppointmentRecord).where(
                AppointmentRecord.id == appt_id, AppointmentRecord.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if appt is None:
        raise BusinessException("未找到预约记录", code=404)
    if current_user.role_code == "counselor" and appt.counselor_id != current_user.id:
        raise BusinessException("无权操作其他咨询师的预约", code=403)
    if appt.status != 0:
        raise BusinessException("仅待确认的预约可执行确认", code=400)

    appt.status = 1
    sched = (
        await db.execute(select(CounselorSchedule).where(CounselorSchedule.id == appt.schedule_id))
    ).scalar_one_or_none()
    db.add(
        NotificationMessage(
            user_id=appt.student_id,
            msg_type="appointment",
            title="咨询预约已确认",
            content=(
                f"你预约的 {sched.schedule_date} {sched.start_time}-{sched.end_time} 咨询已确认，"
                f"地点/方式：{sched.location or '线上加密语音'}。"
                if sched
                else "你的心理咨询预约已确认，请按时参与。"
            ),
            is_read=0,
            related_biz_type="appointment_record",
            related_biz_id=appt.id,
        )
    )
    await db.commit()
    return ok(message="预约已确认并通知考生")


@router.post("/appointments/{appt_id}/complete", summary="咨询师标记预约已完成")
async def complete_appointment(
    appt_id: int,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    appt = (
        await db.execute(
            select(AppointmentRecord).where(
                AppointmentRecord.id == appt_id, AppointmentRecord.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if appt is None:
        raise BusinessException("未找到预约记录", code=404)
    if current_user.role_code == "counselor" and appt.counselor_id != current_user.id:
        raise BusinessException("无权操作其他咨询师的预约", code=403)
    if appt.status != 1:
        raise BusinessException("仅已确认的预约可标记完成", code=400)

    appt.status = 2
    await db.commit()
    return ok(message="预约已标记完成")


@router.post("/appointments/{appt_id}/reschedule", summary="改期预约（释放原名额并校验新时段）")
async def reschedule_appointment(
    appt_id: int,
    body: AppointmentRescheduleRequest,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    appt = (
        await db.execute(
            select(AppointmentRecord).where(
                AppointmentRecord.id == appt_id, AppointmentRecord.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if appt is None:
        raise BusinessException("未找到预约记录", code=404)
    if current_user.role_code == "student" and appt.student_id != current_user.id:
        raise BusinessException("只能改期自己的预约", code=403)
    if current_user.role_code == "counselor" and appt.counselor_id != current_user.id:
        raise BusinessException("只能改期自己的预约", code=403)
    if appt.status not in (0, 1):
        raise BusinessException("当前预约状态不支持改期", code=400)
    if appt.schedule_id == body.new_schedule_id:
        raise BusinessException("新时段与原时段相同", code=400)

    new_sched = (
        await db.execute(
            select(CounselorSchedule).where(
                CounselorSchedule.id == body.new_schedule_id, CounselorSchedule.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if new_sched is None or new_sched.status != 1 or new_sched.booked_count >= new_sched.max_quota:
        raise BusinessException("目标新时段不可预约或已约满", code=409)

    old_sched = (
        await db.execute(select(CounselorSchedule).where(CounselorSchedule.id == appt.schedule_id))
    ).scalar_one_or_none()
    if old_sched:
        old_sched.booked_count = max(0, old_sched.booked_count - 1)
        old_sched.status = compute_schedule_status(old_sched.booked_count, old_sched.max_quota, disabled=(old_sched.status == 0))

    new_sched.booked_count += 1
    new_sched.status = compute_schedule_status(new_sched.booked_count, new_sched.max_quota)

    appt.schedule_id = new_sched.id
    appt.counselor_id = new_sched.counselor_id
    appt.status = 0
    appt.cancel_reason = (body.reason or "改期至新时段").strip()

    db.add(
        NotificationMessage(
            user_id=appt.student_id if current_user.id != appt.student_id else new_sched.counselor_id,
            msg_type="appointment",
            title="咨询预约已改期",
            content=f"预约已调整至 {new_sched.schedule_date} {new_sched.start_time}-{new_sched.end_time}。",
            is_read=0,
            related_biz_type="appointment_record",
            related_biz_id=appt.id,
        )
    )
    await db.commit()
    return ok(message="改期成功，已自动释放原时段名额")


@router.post("/appointments/{appt_id}/cancel", summary="取消预约并自动释放时段名额")
async def cancel_appointment(
    appt_id: int,
    body: AppointmentCancelRequest,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    appt = (
        await db.execute(
            select(AppointmentRecord).where(
                AppointmentRecord.id == appt_id, AppointmentRecord.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if appt is None:
        raise BusinessException("未找到预约记录", code=404)
    if current_user.role_code == "student" and appt.student_id != current_user.id:
        raise BusinessException("只能取消自己的预约", code=403)
    if current_user.role_code == "counselor" and appt.counselor_id != current_user.id:
        raise BusinessException("只能取消自己的预约", code=403)
    if appt.status not in (0, 1):
        raise BusinessException("当前预约状态不可取消", code=400)

    appt.status = 4
    appt.cancel_reason = (body.reason or "用户主动取消").strip()
    sched = (
        await db.execute(select(CounselorSchedule).where(CounselorSchedule.id == appt.schedule_id))
    ).scalar_one_or_none()
    if sched:
        sched.booked_count = max(0, sched.booked_count - 1)
        sched.status = compute_schedule_status(sched.booked_count, sched.max_quota, disabled=(sched.status == 0))

    target_notify = appt.counselor_id if current_user.id == appt.student_id else appt.student_id
    db.add(
        NotificationMessage(
            user_id=target_notify,
            msg_type="appointment",
            title="咨询预约已取消",
            content=f"原预约已取消（说明：{appt.cancel_reason}），对应时段名额已自动释放。",
            is_read=0,
            related_biz_type="appointment_record",
            related_biz_id=appt.id,
        )
    )
    await db.commit()
    return ok(message="预约已取消并释放时段名额")


# ------------------------------------------------------------------
# 三、干预过程记录与闭环跟踪
# ------------------------------------------------------------------

@router.get("/counselor/tickets/{ticket_id}/interventions", summary="查询工单干预过程时间轴")
async def list_interventions(
    ticket_id: int,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    ticket = (
        await db.execute(
            select(WarningTicket).where(WarningTicket.id == ticket_id, WarningTicket.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise BusinessException("未找到指定的预警工单", code=404)
    if current_user.role_code == "counselor" and ticket.counselor_id not in (None, current_user.id):
        raise BusinessException("无权查阅其他咨询师负责工单的干预记录", code=403)

    rows = (
        await db.execute(
            select(InterventionRecord)
            .where(InterventionRecord.ticket_id == ticket_id, InterventionRecord.is_deleted == 0)
            .order_by(desc(InterventionRecord.created_at))
        )
    ).scalars().all()
    counselor_map = await _get_counselor_map(db)

    return ok(
        data={
            "items": [
                {
                    "id": r.id,
                    "counselor_name": (
                        counselor_map[r.counselor_id].nickname or DataDesensitizer.mask_real_name(counselor_map[r.counselor_id].real_name)
                        if r.counselor_id in counselor_map
                        else "咨询师"
                    ),
                    "intervention_mode": r.intervention_mode,
                    "intervention_mode_label": MODE_LABELS.get(r.intervention_mode, r.intervention_mode),
                    "summary": r.summary,
                    "reassess_level": r.reassess_level,
                    "reassess_label": WARNING_LEVEL_LABELS.get(r.reassess_level, "未知"),
                    "conclusion": r.conclusion,
                    "conclusion_label": CONCLUSION_LABELS.get(r.conclusion, r.conclusion),
                    "next_followup_at": r.next_followup_at.isoformat() if r.next_followup_at else None,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        }
    )


@router.post("/counselor/tickets/{ticket_id}/interventions", summary="录入干预记录并推进工单闭环")
async def create_intervention(
    ticket_id: int,
    body: InterventionCreateRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("counselor")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """按标准闭环状态机校验流转，自动更新工单风险等级、状态与结案时间。"""
    ticket = (
        await db.execute(
            select(WarningTicket).where(WarningTicket.id == ticket_id, WarningTicket.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise BusinessException("未找到指定的预警工单", code=404)
    if ticket.counselor_id not in (None, current_user.id):
        raise BusinessException("仅责任咨询师可录入该工单干预记录", code=403)

    target_status = CONCLUSION_TO_TICKET_STATUS[body.conclusion]
    validate_ticket_transition(ticket.status, target_status)

    rec = InterventionRecord(
        ticket_id=ticket.id,
        counselor_id=current_user.id,
        intervention_mode=body.intervention_mode,
        summary=body.summary.strip(),
        reassess_level=body.reassess_level,
        conclusion=body.conclusion,
        next_followup_at=body.next_followup_at,
    )
    db.add(rec)

    ticket.counselor_id = current_user.id
    ticket.warning_level = body.reassess_level
    ticket.status = target_status
    if target_status in (5, 6):
        ticket.closed_at = datetime.now()

    if body.conclusion in ("downgrade", "close"):
        db.add(
            NotificationMessage(
                user_id=ticket.student_id,
                msg_type="warning_care",
                title="一次温暖的阶段回访小结",
                content="很高兴看到你的状态正在逐步趋稳。若后续备考路上感到紧绷，欢迎随时回来打卡或预约交流。",
                is_read=0,
                related_biz_type="warning_ticket",
                related_biz_id=ticket.id,
            )
        )
    await db.commit()

    await write_audit_log(
        db,
        module_name="干预闭环",
        action_type="create_intervention",
        request_path=request.url.path,
        operator=current_user,
        target_table="intervention_record",
        target_id=str(ticket.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"conclusion": body.conclusion, "target_status": target_status, "reassess_level": body.reassess_level},
        is_high_risk=True,
    )
    return ok(
        data={"ticket_status": target_status, "ticket_status_label": TICKET_STATUS_LABELS.get(target_status, "")},
        message=f"干预记录已归档，工单已流转至「{TICKET_STATUS_LABELS.get(target_status, '')}」",
    )


# ------------------------------------------------------------------
# 四、危机事件一键上报与多方协同转介联动
# ------------------------------------------------------------------

@router.get("/crisis-referrals", summary="查询高危危机上报与转介协同列表")
async def list_crisis_referrals(
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(CrisisReferral).where(CrisisReferral.is_deleted == 0)
    if current_user.role_code == "counselor":
        stmt = stmt.where(CrisisReferral.reporter_id == current_user.id)
    rows = (await db.execute(stmt.order_by(desc(CrisisReferral.created_at)))).scalars().all()
    counselor_map = await _get_counselor_map(db)

    items = []
    for r in rows:
        ticket = (
            await db.execute(select(WarningTicket).where(WarningTicket.id == r.ticket_id))
        ).scalar_one_or_none()
        student = (
            await db.execute(select(SysUser).where(SysUser.id == ticket.student_id))
            if ticket
            else None
        )
        stu_obj = student.scalar_one_or_none() if student else None
        rep = counselor_map.get(r.reporter_id)
        items.append(
            {
                "id": r.id,
                "ticket_id": r.ticket_id,
                "ticket_no": ticket.ticket_no if ticket else "",
                "student_name_masked": DataDesensitizer.mask_real_name(stu_obj.real_name) if stu_obj else "",
                "student_phone_masked": DataDesensitizer.mask_phone(stu_obj.phone) if stu_obj else "",
                "emergency_contact_masked": (
                    f"{DataDesensitizer.mask_real_name(stu_obj.emergency_contact_name)} / "
                    f"{DataDesensitizer.mask_phone(stu_obj.emergency_contact_phone)}"
                    if stu_obj and stu_obj.emergency_contact_name
                    else "未登记"
                ),
                "reporter_name": rep.nickname or DataDesensitizer.mask_real_name(rep.real_name) if rep else "咨询师",
                "crisis_level": r.crisis_level,
                "crisis_level_label": WARNING_LEVEL_LABELS.get(r.crisis_level, "高危"),
                "reason_detail": r.reason_detail,
                "emergency_contact_notified": r.emergency_contact_notified,
                "referral_target": r.referral_target or "",
                "referral_status": r.referral_status,
                "referral_status_label": REFERRAL_STATUS_LABELS.get(r.referral_status, "未知"),
                "coordination_note": r.coordination_note or "",
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return ok(data={"items": items, "total": len(items)})


@router.post("/counselor/tickets/{ticket_id}/crisis-report", summary="一键危机上报并通知全部管理员")
async def report_crisis(
    ticket_id: int,
    body: CrisisReportRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("counselor")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """将工单升级为「已转介(6)」，生成待审核转介单并向管理员发送高敏告警消息。"""
    ticket = (
        await db.execute(
            select(WarningTicket).where(WarningTicket.id == ticket_id, WarningTicket.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise BusinessException("未找到指定的预警工单", code=404)

    validate_ticket_transition(ticket.status, 6)
    ticket.counselor_id = current_user.id
    ticket.warning_level = 3
    ticket.status = 6
    ticket.priority = 4
    ticket.closed_at = datetime.now()

    referral = CrisisReferral(
        ticket_id=ticket.id,
        reporter_id=current_user.id,
        crisis_level=body.crisis_level,
        reason_detail=body.reason_detail.strip(),
        emergency_contact_notified=body.emergency_contact_notified,
        referral_target=(body.referral_target or "").strip() or None,
        referral_status=0,
        coordination_note=(body.coordination_note or "").strip() or None,
    )
    db.add(referral)
    await db.flush()

    # 同步向所有启用状态的系统管理员推送高敏站内告警
    admins = (
        await db.execute(
            select(SysUser).where(SysUser.role_code == "admin", SysUser.status == 1, SysUser.is_deleted == 0)
        )
    ).scalars().all()
    for admin in admins:
        db.add(
            NotificationMessage(
                user_id=admin.id,
                msg_type="warning_care",
                title=f"【高危危机上报】工单 {ticket.ticket_no}",
                content=(
                    f"咨询师 {current_user.nickname or DataDesensitizer.mask_real_name(current_user.real_name)} "
                    f"已上报危机转介单，请立即前往“危机转介协同”模块审核跟进。"
                ),
                is_read=0,
                related_biz_type="crisis_referral",
                related_biz_id=referral.id,
            )
        )

    await db.commit()

    await write_audit_log(
        db,
        module_name="危机转介",
        action_type="report_crisis",
        request_path=request.url.path,
        operator=current_user,
        target_table="crisis_referral",
        target_id=str(referral.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"ticket_no": ticket.ticket_no, "crisis_level": body.crisis_level},
        is_high_risk=True,
    )
    return ok(data={"referral_id": referral.id}, message="危机上报成功，工单已升级为「已转介」并通知管理员协同处置")


@router.put("/crisis-referrals/{referral_id}", summary="更新危机转介协同处置状态")
async def update_crisis_referral(
    referral_id: int,
    body: CrisisUpdateRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("counselor", "admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    referral = (
        await db.execute(
            select(CrisisReferral).where(
                CrisisReferral.id == referral_id, CrisisReferral.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if referral is None:
        raise BusinessException("未找到该危机转介记录", code=404)
    if current_user.role_code == "counselor" and referral.reporter_id != current_user.id:
        raise BusinessException("仅上报咨询师或系统管理员可更新协同状态", code=403)

    referral.referral_status = body.referral_status
    referral.emergency_contact_notified = body.emergency_contact_notified
    referral.referral_target = (body.referral_target or "").strip() or None
    referral.coordination_note = (body.coordination_note or "").strip() or None
    await db.commit()

    await write_audit_log(
        db,
        module_name="危机转介",
        action_type="update_referral",
        request_path=request.url.path,
        operator=current_user,
        target_table="crisis_referral",
        target_id=str(referral.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"referral_status": body.referral_status},
        is_high_risk=True,
    )
    return ok(
        message=f"协同处置状态已更新为「{REFERRAL_STATUS_LABELS.get(body.referral_status, '')}」"
    )
