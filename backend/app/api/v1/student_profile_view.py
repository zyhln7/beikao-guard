"""
考生端【个人压力画像与多维展示】、【压力趋势曲线与阶段预警】与【独立测评报告解读与建议】接口模块。
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.desensitize import PREP_STAGE_LABELS, WARNING_LEVEL_LABELS
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import (
    AssessmentRecord,
    DailyCheckin,
    ScaleInfo,
    StressTag,
    StudySleepLog,
    SysUser,
    UserStressProfile,
)
from app.services.assessment_service import CRISIS_HOTLINE_TIP
from app.services.profile_engine import (
    build_actionable_suggestions,
    count_consecutive_rise_days,
    load_active_scoring_model,
    recompute_user_profile,
)

router = APIRouter(prefix="/student", tags=["考生端-压力画像、趋势预警与独立报告"])

TAG_CATEGORY_LABELS: dict[str, str] = {
    "emotion": "情绪体验",
    "sleep": "生理作息",
    "cognition": "认知归因",
    "stage": "考期特征",
}


def _profile_to_vo(p: UserStressProfile, tag_meta_map: dict[str, dict]) -> dict:
    raw_tags = p.matched_tags_json or []
    tag_details = []
    for name in raw_tags:
        meta = tag_meta_map.get(name, {})
        tag_details.append(
            {
                "name": name,
                "category": meta.get("category", "emotion"),
                "category_label": TAG_CATEGORY_LABELS.get(meta.get("category", "emotion"), "综合特征"),
                "description": meta.get("description", "由系统根据近期量表与作息行为自动匹配"),
                "risk_hint_level": meta.get("risk_hint_level", p.warning_level),
            }
        )
    return {
        "snapshot_date": str(p.snapshot_date),
        "dimensions": [
            {"key": "dim_academic_load", "name": "学业负荷", "value": float(p.dim_academic_load)},
            {"key": "dim_time_anxiety", "name": "时间焦虑", "value": float(p.dim_time_anxiety)},
            {"key": "dim_self_efficacy", "name": "自我效能", "value": float(p.dim_self_efficacy)},
            {"key": "dim_somatic_symptom", "name": "躯体症状", "value": float(p.dim_somatic_symptom)},
            {"key": "dim_social_support", "name": "社会支持", "value": float(p.dim_social_support)},
        ],
        "overall_score": float(p.overall_score),
        "warning_level": p.warning_level,
        "warning_label": WARNING_LEVEL_LABELS.get(p.warning_level, "未知"),
        "matched_tags": raw_tags,
        "tag_details": tag_details,
        "summary_note": p.summary_note or "",
    }


@router.get("/profile", summary="获取本人最新五维压力画像与上次快照对比")
async def get_my_profile(
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """返回最新与前一次画像快照（支撑雷达图叠加对比）、标签释义及当前模型说明。"""
    snapshots = (
        await db.execute(
            select(UserStressProfile)
            .where(UserStressProfile.user_id == current_user.id, UserStressProfile.is_deleted == 0)
            .order_by(desc(UserStressProfile.snapshot_date))
            .limit(2)
        )
    ).scalars().all()

    tags = (
        await db.execute(select(StressTag).where(StressTag.is_deleted == 0))
    ).scalars().all()
    tag_meta_map = {
        t.tag_name: {
            "category": t.category,
            "description": t.description or "",
            "risk_hint_level": t.risk_hint_level,
        }
        for t in tags
    }

    latest_vo = _profile_to_vo(snapshots[0], tag_meta_map) if snapshots else None
    prev_vo = _profile_to_vo(snapshots[1], tag_meta_map) if len(snapshots) >= 2 else None
    model = await load_active_scoring_model(db)

    suggestions: list[str] = []
    if snapshots:
        s0 = snapshots[0]
        suggestions = build_actionable_suggestions(
            {
                "dim_academic_load": float(s0.dim_academic_load),
                "dim_time_anxiety": float(s0.dim_time_anxiety),
                "dim_self_efficacy": float(s0.dim_self_efficacy),
                "dim_somatic_symptom": float(s0.dim_somatic_symptom),
                "dim_social_support": float(s0.dim_social_support),
            },
            s0.warning_level,
            s0.warning_level >= 3,
        )

    return ok(
        data={
            "latest": latest_vo,
            "previous": prev_vo,
            "suggestions": suggestions,
            "model_name": model["model_name"],
            "hotline_tip": CRISIS_HOTLINE_TIP if (snapshots and snapshots[0].warning_level >= 3) else None,
        },
        message="个人压力画像获取成功",
    )


@router.post("/profile/recompute", summary="立即重新生成本人今日五维压力画像快照")
async def trigger_recompute_profile(
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """手动触发重算当日画像快照，便于实时联调与答辩演示。"""
    result = await recompute_user_profile(
        db, current_user, trigger_source="manual_recompute", create_ticket_if_needed=True
    )
    return ok(data=result, message="五维压力画像已按最新数据重新生成")


@router.get("/trends", summary="获取压力趋势曲线与阶段预警时间轴")
async def get_my_trends(
    range_key: str = Query(default="30d", alias="range", pattern="^(7d|30d|all)$"),
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """聚合压力画像指数曲线、每日主观打卡分、模考关键节点与阶段预警提示。"""
    since_date = None
    if range_key == "7d":
        since_date = date.today() - timedelta(days=7)
    elif range_key == "30d":
        since_date = date.today() - timedelta(days=30)

    prof_stmt = select(UserStressProfile).where(
        UserStressProfile.user_id == current_user.id, UserStressProfile.is_deleted == 0
    )
    chk_stmt = select(DailyCheckin).where(
        DailyCheckin.user_id == current_user.id, DailyCheckin.is_deleted == 0
    )
    log_stmt = select(StudySleepLog).where(
        StudySleepLog.user_id == current_user.id, StudySleepLog.is_deleted == 0
    )
    if since_date is not None:
        prof_stmt = prof_stmt.where(UserStressProfile.snapshot_date >= since_date)
        chk_stmt = chk_stmt.where(DailyCheckin.checkin_date >= since_date)
        log_stmt = log_stmt.where(StudySleepLog.log_date >= since_date)

    profiles = (await db.execute(prof_stmt.order_by(asc(UserStressProfile.snapshot_date)))).scalars().all()
    checkins = (await db.execute(chk_stmt.order_by(asc(DailyCheckin.checkin_date)))).scalars().all()
    study_logs = (await db.execute(log_stmt.order_by(asc(StudySleepLog.log_date)))).scalars().all()

    profile_map = {str(p.snapshot_date): p for p in profiles}
    checkin_map = {str(c.checkin_date): c for c in checkins}
    mock_map = {str(s.log_date): s for s in study_logs if s.mock_score is not None}

    all_dates = sorted(set(profile_map.keys()) | set(checkin_map.keys()) | set(mock_map.keys()))
    series_points = []
    stage_alerts = []

    for d_str in all_dates:
        p = profile_map.get(d_str)
        c = checkin_map.get(d_str)
        m = mock_map.get(d_str)
        series_points.append(
            {
                "date": d_str,
                "overall_score": float(p.overall_score) if p else None,
                "warning_level": p.warning_level if p else None,
                "checkin_stress_pct": c.stress_score * 10 if c else None,
                "mood_tag": c.mood_tag if c else None,
                "mock_event": (
                    {
                        "subject": m.mock_subject or "模考",
                        "score": float(m.mock_score),
                        "delta": float(m.mock_delta) if m.mock_delta is not None else None,
                    }
                    if m
                    else None
                ),
            }
        )
        if p and p.warning_level >= 1:
            stage_alerts.append(
                {
                    "date": d_str,
                    "type": "profile_warning",
                    "warning_level": p.warning_level,
                    "warning_label": WARNING_LEVEL_LABELS.get(p.warning_level, "未知"),
                    "title": f"画像判定：{WARNING_LEVEL_LABELS.get(p.warning_level, '')}（{float(p.overall_score):.1f} 分）",
                    "detail": p.summary_note or "请留意近期负荷节奏。",
                }
            )
        if m and m.mock_delta is not None and float(m.mock_delta) <= -10:
            stage_alerts.append(
                {
                    "date": d_str,
                    "type": "mock_drop",
                    "warning_level": 1,
                    "warning_label": "阶段节点提示",
                    "title": f"模考波动提醒：{m.mock_subject or '科目'} 波动 {float(m.mock_delta):.1f} 分",
                    "detail": "单次模考起伏不代表最终水平，建议拆解错题而非自我否定。",
                }
            )

    rise_days = count_consecutive_rise_days([c.stress_score for c in checkins[-7:]])
    stage_banner = {
        "prep_stage_label": PREP_STAGE_LABELS.get(current_user.prep_stage or "", "未设置"),
        "consecutive_rise_days": rise_days,
        "risk_tip": (
            f"近期打卡主观压力分连续上升 {rise_days} 天，建议及时安排一次呼吸放松或主动预约咨询师聊聊。"
            if rise_days >= 3
            else "当前压力趋势整体平稳，请继续保持规律作息与阶段性复盘。"
        ),
        "level": 1 if rise_days >= 3 else 0,
    }
    if profiles and profiles[-1].warning_level >= 2:
        stage_banner["level"] = profiles[-1].warning_level
        stage_banner["risk_tip"] = profiles[-1].summary_note or stage_banner["risk_tip"]

    return ok(
        data={
            "range": range_key,
            "series": series_points,
            "stage_alerts": list(reversed(stage_alerts)),
            "stage_banner": stage_banner,
            "thresholds": [
                {"level": 1, "name": "轻度关注", "value": 60, "color": "#c4841d"},
                {"level": 2, "name": "中度预警", "value": 75, "color": "#d46b27"},
                {"level": 3, "name": "高危危机", "value": 85, "color": "#c2414b"},
            ],
        },
        message="压力趋势与阶段预警获取成功",
    )


@router.get("/assessments/{record_id}/report", summary="获取独立测评报告详情与行动建议清单")
async def get_full_assessment_report(
    record_id: int,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """生成可供独立报告页渲染与打印导出 PDF 的增强版测评报告。"""
    row = (
        await db.execute(
            select(AssessmentRecord, ScaleInfo.scale_name, ScaleInfo.max_score)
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

    rec, scale_name, max_score = row

    # 查找本人上一次同量表测评用于对比
    prev_rec = (
        await db.execute(
            select(AssessmentRecord)
            .where(
                AssessmentRecord.user_id == current_user.id,
                AssessmentRecord.scale_id == rec.scale_id,
                AssessmentRecord.id < rec.id,
                AssessmentRecord.is_deleted == 0,
            )
            .order_by(desc(AssessmentRecord.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    raw_dims = rec.dimension_scores_json or {}
    dims_for_tips = {
        "dim_academic_load": float(raw_dims.get("academic_load", 50.0)),
        "dim_time_anxiety": float(raw_dims.get("time_anxiety", 50.0)),
        "dim_self_efficacy": float(raw_dims.get("self_efficacy", 55.0)),
        "dim_somatic_symptom": float(raw_dims.get("somatic_symptom", 45.0)),
        "dim_social_support": float(raw_dims.get("social_support", 55.0)),
    }
    action_checklist = build_actionable_suggestions(
        dims_for_tips, rec.warning_level, rec.crisis_triggered == 1
    )

    dim_list = [
        {"key": "academic_load", "name": "学业负荷", "score": dims_for_tips["dim_academic_load"], "direction": "越高压力越大"},
        {"key": "time_anxiety", "name": "时间焦虑", "score": dims_for_tips["dim_time_anxiety"], "direction": "越高压力越大"},
        {"key": "self_efficacy", "name": "自我效能", "score": dims_for_tips["dim_self_efficacy"], "direction": "越高越稳健"},
        {"key": "somatic_symptom", "name": "躯体症状", "score": dims_for_tips["dim_somatic_symptom"], "direction": "越高症状越明显"},
        {"key": "social_support", "name": "社会支持", "score": dims_for_tips["dim_social_support"], "direction": "越高支持越充足"},
    ]

    return ok(
        data={
            "id": rec.id,
            "scale_id": rec.scale_id,
            "scale_code": rec.scale_code,
            "scale_name": scale_name or rec.scale_code,
            "max_score": max_score or 40,
            "total_score": rec.total_score,
            "previous_score": prev_rec.total_score if prev_rec else None,
            "score_delta": (rec.total_score - prev_rec.total_score) if prev_rec else None,
            "level_name": rec.level_name or "",
            "warning_level": rec.warning_level,
            "warning_label": WARNING_LEVEL_LABELS.get(rec.warning_level, "未知"),
            "crisis_triggered": bool(rec.crisis_triggered),
            "report_summary": rec.report_summary or "",
            "advice_text": rec.advice_text or "",
            "duration_seconds": rec.duration_seconds or 0,
            "created_at": rec.created_at.isoformat() if rec.created_at else None,
            "dimensions": dim_list,
            "action_checklist": action_checklist,
            "hotline_tip": CRISIS_HOTLINE_TIP if (rec.warning_level >= 3 or rec.crisis_triggered == 1) else None,
        },
        message="独立测评报告获取成功",
    )
