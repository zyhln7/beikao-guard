"""
考生端【心理量表测评与报告解读】接口模块。

支持获取启用量表、拉取题目（不暴露常模评分标准防诱导作答）、提交即时评分、
自动生成预警工单与关爱提醒，以及历史报告列表与详情复查。
"""

import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.desensitize import WARNING_LEVEL_LABELS
from app.core.exceptions import BusinessException
from app.core.response import ok, ok_page
from app.db.session import get_db
from app.models.entities import (
    AssessmentRecord,
    NotificationMessage,
    ScaleInfo,
    ScaleNormRule,
    ScaleQuestion,
    SysUser,
    WarningTicket,
)
from app.schemas.modules import AssessmentSubmitRequest
from app.services.assessment_service import (
    CRISIS_HOTLINE_TIP,
    score_assessment_pure,
)

router = APIRouter(prefix="/student", tags=["考生端-心理量表测评"])

CATEGORY_LABELS: dict[str, str] = {
    "stress": "感知压力",
    "anxiety": "焦虑筛查",
    "depression": "抑郁筛查",
}


def _generate_ticket_no() -> str:
    """生成带日期与随机尾码的唯一预警工单编号。"""
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    suffix = secrets.randbelow(900) + 100
    return f"WT{stamp}{suffix}"


def _serialize_record(record: AssessmentRecord, scale_name: str | None = None) -> dict:
    return {
        "id": record.id,
        "scale_id": record.scale_id,
        "scale_code": record.scale_code,
        "scale_name": scale_name or record.scale_code,
        "total_score": record.total_score,
        "dimension_scores": record.dimension_scores_json or {},
        "level_name": record.level_name or "",
        "warning_level": record.warning_level,
        "warning_label": WARNING_LEVEL_LABELS.get(record.warning_level, "未知"),
        "crisis_triggered": bool(record.crisis_triggered),
        "report_summary": record.report_summary or "",
        "advice_text": record.advice_text or "",
        "duration_seconds": record.duration_seconds or 0,
        "hotline_tip": CRISIS_HOTLINE_TIP if record.warning_level >= 3 else None,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.get("/scales", summary="获取可用心理量表列表（含本人最近一次测评摘要）")
async def list_available_scales(
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """返回考生端可作答的启用状态量表清单。"""
    scales = (
        await db.execute(
            select(ScaleInfo)
            .where(ScaleInfo.is_enabled == 1, ScaleInfo.is_deleted == 0)
            .order_by(asc(ScaleInfo.sort_order), asc(ScaleInfo.id))
        )
    ).scalars().all()

    items = []
    for scale in scales:
        latest = (
            await db.execute(
                select(AssessmentRecord)
                .where(
                    AssessmentRecord.user_id == current_user.id,
                    AssessmentRecord.scale_id == scale.id,
                    AssessmentRecord.is_deleted == 0,
                )
                .order_by(desc(AssessmentRecord.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        items.append(
            {
                "id": scale.id,
                "scale_code": scale.scale_code,
                "scale_name": scale.scale_name,
                "version": scale.version,
                "category": scale.category,
                "category_label": CATEGORY_LABELS.get(scale.category, scale.category),
                "description": scale.description or "",
                "question_count": scale.question_count,
                "min_score": scale.min_score,
                "max_score": scale.max_score,
                "estimate_minutes": scale.estimate_minutes,
                "last_record": _serialize_record(latest, scale.scale_name) if latest else None,
            }
        )
    return ok(data={"items": items, "total": len(items)}, message="可用量表列表获取成功")


@router.get("/scales/{scale_id}", summary="获取指定量表完整题目以供在线作答")
async def get_scale_for_taking(
    scale_id: int,
    _: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """仅返回题干与选项，不返回反向计分标记、危机标记与常模阈值，保证测评效度。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(
                ScaleInfo.id == scale_id, ScaleInfo.is_enabled == 1, ScaleInfo.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("该量表不存在或已停用", code=404)

    questions = (
        await db.execute(
            select(ScaleQuestion)
            .where(ScaleQuestion.scale_id == scale_id, ScaleQuestion.is_deleted == 0)
            .order_by(asc(ScaleQuestion.question_no))
        )
    ).scalars().all()
    if not questions:
        raise BusinessException("该量表暂未配置题目，请联系管理员", code=400)

    return ok(
        data={
            "scale": {
                "id": scale.id,
                "scale_code": scale.scale_code,
                "scale_name": scale.scale_name,
                "version": scale.version,
                "description": scale.description or "",
                "question_count": len(questions),
                "estimate_minutes": scale.estimate_minutes,
            },
            "questions": [
                {
                    "id": q.id,
                    "question_no": q.question_no,
                    "content": q.content,
                    "options": q.options_json or [],
                }
                for q in questions
            ],
        },
        message="量表题目加载成功",
    )


@router.post("/scales/{scale_id}/submit", summary="提交量表作答并即时生成解读报告")
async def submit_assessment(
    scale_id: int,
    body: AssessmentSubmitRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """校验全题必答、执行计分与危机筛查，必要时自动创建预警工单与关爱通知。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(
                ScaleInfo.id == scale_id, ScaleInfo.is_enabled == 1, ScaleInfo.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("该量表不存在或已停用", code=404)

    questions = (
        await db.execute(
            select(ScaleQuestion)
            .where(ScaleQuestion.scale_id == scale_id, ScaleQuestion.is_deleted == 0)
            .order_by(asc(ScaleQuestion.question_no))
        )
    ).scalars().all()
    norms = (
        await db.execute(
            select(ScaleNormRule)
            .where(ScaleNormRule.scale_id == scale_id, ScaleNormRule.is_deleted == 0)
            .order_by(asc(ScaleNormRule.min_score))
        )
    ).scalars().all()

    scored = score_assessment_pure(
        questions=[
            {
                "question_no": q.question_no,
                "dimension": q.dimension,
                "options_json": q.options_json,
                "is_reverse": q.is_reverse,
                "is_crisis_item": q.is_crisis_item,
                "crisis_threshold": q.crisis_threshold,
            }
            for q in questions
        ],
        norm_rules=[
            {
                "level_name": n.level_name,
                "min_score": n.min_score,
                "max_score": n.max_score,
                "warning_level": n.warning_level,
                "interpretation": n.interpretation,
                "suggestion": n.suggestion,
            }
            for n in norms
        ],
        answers=body.answers,
    )

    record = AssessmentRecord(
        user_id=current_user.id,
        scale_id=scale.id,
        scale_code=scale.scale_code,
        answers_json=body.answers,
        total_score=scored["total_score"],
        dimension_scores_json=scored["dimension_scores"],
        level_name=scored["level_name"],
        warning_level=scored["warning_level"],
        crisis_triggered=scored["crisis_triggered"],
        report_summary=scored["report_summary"],
        advice_text=scored["advice_text"],
        duration_seconds=body.duration_seconds,
    )
    db.add(record)
    await db.flush()

    created_ticket_no: str | None = None
    # 橙色(2)或红色(3)预警自动进入干预工单队列，实现主动发现
    if scored["warning_level"] >= 2:
        now = datetime.now()
        due_delta = timedelta(hours=2) if scored["warning_level"] >= 3 else timedelta(hours=24)
        source = "crisis_item" if scored["crisis_triggered"] == 1 else "assessment"
        reason = (
            f"{scale.scale_code} 命中危机安全筛查项，触发高危一票否决关爱响应"
            if scored["crisis_triggered"] == 1
            else f"{scale.scale_code} 测评结果达到 {scored['level_name']}（总分 {scored['total_score']} 分）"
        )
        ticket = WarningTicket(
            ticket_no=_generate_ticket_no(),
            student_id=current_user.id,
            counselor_id=None,
            warning_level=scored["warning_level"],
            trigger_source=source,
            trigger_reason=reason,
            trigger_score=scored["total_score"],
            status=0,
            priority=4 if scored["warning_level"] >= 3 else 3,
            due_at=now + due_delta,
        )
        db.add(ticket)
        await db.flush()
        created_ticket_no = ticket.ticket_no

        db.add(
            NotificationMessage(
                user_id=current_user.id,
                msg_type="warning_care",
                title="收到你刚才完成的测评，我们始终在这里",
                content=scored["advice_text"],
                is_read=0,
                related_biz_type="warning_ticket",
                related_biz_id=ticket.id,
            )
        )
    elif scored["warning_level"] == 1:
        db.add(
            NotificationMessage(
                user_id=current_user.id,
                msg_type="push_article",
                title=f"关于本次 {scale.scale_code} 测评的小提示",
                content=scored["advice_text"],
                is_read=0,
                related_biz_type="assessment_record",
                related_biz_id=record.id,
            )
        )

    await db.commit()
    await db.refresh(record)

    # 双模式触发：提交量表后自动重算当日五维压力画像快照（此处已按需建单，关闭重复建单）
    try:
        from app.services.profile_engine import recompute_user_profile

        await recompute_user_profile(
            db, current_user, trigger_source="assessment", create_ticket_if_needed=False
        )
    except Exception:
        pass

    payload = _serialize_record(record, scale.scale_name)
    payload["ticket_no"] = created_ticket_no
    return ok(data=payload, message="测评提交成功，已为您生成专属解读报告")


@router.get("/assessments", summary="分页查询本人历史量表测评记录")
async def list_my_assessments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """按提交时间倒序返回当前考生的测评记录。"""
    base_where = [
        AssessmentRecord.user_id == current_user.id,
        AssessmentRecord.is_deleted == 0,
    ]
    total = int(
        (await db.execute(select(func.count(AssessmentRecord.id)).where(*base_where))).scalar_one()
    )
    rows = (
        await db.execute(
            select(AssessmentRecord, ScaleInfo.scale_name)
            .join(ScaleInfo, ScaleInfo.id == AssessmentRecord.scale_id, isouter=True)
            .where(*base_where)
            .order_by(desc(AssessmentRecord.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    items = [_serialize_record(rec, name) for rec, name in rows]
    return ok_page(items=items, total=total, page=page, page_size=page_size)


@router.get("/assessments/{record_id}", summary="获取本人单次测评报告详情")
async def get_my_assessment_detail(
    record_id: int,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """校验归属权后返回本人测评报告详情及原始作答。"""
    row = (
        await db.execute(
            select(AssessmentRecord, ScaleInfo.scale_name)
            .join(ScaleInfo, ScaleInfo.id == AssessmentRecord.scale_id, isouter=True)
            .where(
                AssessmentRecord.id == record_id,
                AssessmentRecord.user_id == current_user.id,
                AssessmentRecord.is_deleted == 0,
            )
        )
    ).first()
    if row is None:
        raise BusinessException("未找到该测评报告", code=404)

    record, scale_name = row
    data = _serialize_record(record, scale_name)
    data["answers"] = record.answers_json or {}
    return ok(data=data, message="测评报告详情获取成功")
