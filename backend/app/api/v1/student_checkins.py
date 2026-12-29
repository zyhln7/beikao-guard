"""
考生端【每日自评打卡与压力状态日常记录】接口模块。

支持按日记录主观压力分（1-10）、情绪标签（必填），以及精力动力指数、
躯体化反应多选、压力触发事件与文字心情日记（选填）；同日重复提交自动更新。
"""

from collections import Counter
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import DailyCheckin, NotificationMessage, SysUser
from app.schemas.modules import DailyCheckinSaveRequest

router = APIRouter(prefix="/student/checkins", tags=["考生端-自评打卡与压力状态记录"])


def _serialize_checkin(item: DailyCheckin) -> dict:
    return {
        "id": item.id,
        "checkin_date": str(item.checkin_date),
        "stress_score": item.stress_score,
        "mood_tag": item.mood_tag,
        "energy_score": item.energy_score,
        "somatic_symptoms": item.somatic_symptoms_json or [],
        "trigger_event": item.trigger_event or "",
        "mood_diary": item.mood_diary or "",
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


async def _check_consecutive_rise_care(db: AsyncSession, user_id: int, latest_score: int) -> str | None:
    """检查近 3 天是否连续压力上升或单日 >= 9，满足时写入温和关爱消息。"""
    recent = (
        await db.execute(
            select(DailyCheckin)
            .where(DailyCheckin.user_id == user_id, DailyCheckin.is_deleted == 0)
            .order_by(desc(DailyCheckin.checkin_date))
            .limit(3)
        )
    ).scalars().all()

    hint_msg: str | None = None
    if latest_score >= 9:
        hint_msg = (
            "注意到你今天的主观压力感比较强，辛苦了。今晚不妨先放下多余的任务，"
            "做几轮 4-7-8 深呼吸，或预约咨询师聊聊帮你分担。"
        )
    elif len(recent) == 3:
        s_today, s_prev, s_old = recent[0].stress_score, recent[1].stress_score, recent[2].stress_score
        if s_old < s_prev < s_today:
            hint_msg = (
                f"系统温柔提醒：你近 3 天的压力感有连续上升趋势（{s_old} → {s_prev} → {s_today}），"
                "建议留出 10 分钟散步或听一段放松引导音频，及时给身心减压。"
            )

    if hint_msg:
        db.add(
            NotificationMessage(
                user_id=user_id,
                msg_type="warning_care",
                title="一份来自心晴守护的小小关怀",
                content=hint_msg,
                is_read=0,
                related_biz_type="daily_checkin",
            )
        )
    return hint_msg


@router.get("", summary="查询本人打卡与压力状态历史记录及统计摘要")
async def list_checkins(
    mood_tag: str | None = Query(default=None, description="按情绪标签筛选"),
    start_date: date | None = Query(default=None, description="起始日期"),
    end_date: date | None = Query(default=None, description="结束日期"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """分页返回本人打卡记录，并附带近 14 天趋势与高频躯体化症状统计。"""
    conditions = [DailyCheckin.user_id == current_user.id, DailyCheckin.is_deleted == 0]
    if mood_tag and mood_tag.strip():
        conditions.append(DailyCheckin.mood_tag == mood_tag.strip())
    if start_date:
        conditions.append(DailyCheckin.checkin_date >= start_date)
    if end_date:
        conditions.append(DailyCheckin.checkin_date <= end_date)

    total = int((await db.execute(select(func.count(DailyCheckin.id)).where(*conditions))).scalar_one())
    rows = (
        await db.execute(
            select(DailyCheckin)
            .where(*conditions)
            .order_by(desc(DailyCheckin.checkin_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    # 计算近 14 天趋势曲线与症状频次
    recent_14 = list(
        reversed(
            (
                await db.execute(
                    select(DailyCheckin)
                    .where(DailyCheckin.user_id == current_user.id, DailyCheckin.is_deleted == 0)
                    .order_by(desc(DailyCheckin.checkin_date))
                    .limit(14)
                )
            ).scalars().all()
        )
    )
    symptom_counter: Counter[str] = Counter()
    for item in recent_14:
        for sym in item.somatic_symptoms_json or []:
            symptom_counter[str(sym)] += 1

    today_record = (
        await db.execute(
            select(DailyCheckin).where(
                DailyCheckin.user_id == current_user.id,
                DailyCheckin.checkin_date == date.today(),
                DailyCheckin.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()

    return ok(
        data={
            "items": [_serialize_checkin(r) for r in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
            "today_checkin": _serialize_checkin(today_record) if today_record else None,
            "trend_14d": [
                {
                    "date": str(r.checkin_date),
                    "stress_score": r.stress_score,
                    "energy_score": r.energy_score,
                    "mood_tag": r.mood_tag,
                }
                for r in recent_14
            ],
            "symptom_stats": [
                {"name": name, "count": count}
                for name, count in symptom_counter.most_common(8)
            ],
        },
        message="打卡与压力记录获取成功",
    )


@router.post("", summary="提交今日自评打卡或补录指定日期压力状态（同日自动更新）")
async def save_checkin(
    body: DailyCheckinSaveRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """新增或按日期覆盖更新本人打卡记录，并自动检测连续压力爬坡提醒。"""
    existing = (
        await db.execute(
            select(DailyCheckin).where(
                DailyCheckin.user_id == current_user.id,
                DailyCheckin.checkin_date == body.checkin_date,
            )
        )
    ).scalar_one_or_none()

    cleaned_symptoms = [s.strip() for s in body.somatic_symptoms if s and s.strip()]
    if existing:
        existing.stress_score = body.stress_score
        existing.mood_tag = body.mood_tag.strip()
        existing.energy_score = body.energy_score
        existing.somatic_symptoms_json = cleaned_symptoms
        existing.trigger_event = (body.trigger_event or "").strip() or None
        existing.mood_diary = (body.mood_diary or "").strip() or None
        existing.is_deleted = 0
        record = existing
        action_msg = "当日打卡与压力记录已更新"
    else:
        record = DailyCheckin(
            user_id=current_user.id,
            checkin_date=body.checkin_date,
            stress_score=body.stress_score,
            mood_tag=body.mood_tag.strip(),
            energy_score=body.energy_score,
            somatic_symptoms_json=cleaned_symptoms,
            trigger_event=(body.trigger_event or "").strip() or None,
            mood_diary=(body.mood_diary or "").strip() or None,
        )
        db.add(record)
        action_msg = "打卡记录保存成功"

    await db.flush()
    care_hint = await _check_consecutive_rise_care(db, current_user.id, body.stress_score)
    await db.commit()
    await db.refresh(record)

    # 双模式触发：打卡保存后自动重算当日五维压力画像快照并检测滑动窗口预警
    try:
        from app.services.profile_engine import recompute_user_profile

        await recompute_user_profile(
            db, current_user, trigger_source="checkin_window", create_ticket_if_needed=True
        )
    except Exception:
        pass

    data = _serialize_checkin(record)
    data["care_hint"] = care_hint
    return ok(data=data, message=action_msg)


@router.put("/{checkin_id}", summary="编辑本人指定压力状态记录")
async def update_checkin(
    checkin_id: int,
    body: DailyCheckinSaveRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """编辑本人已有记录（禁止跨用户操作）。"""
    record = (
        await db.execute(
            select(DailyCheckin).where(
                DailyCheckin.id == checkin_id,
                DailyCheckin.user_id == current_user.id,
                DailyCheckin.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise BusinessException("未找到该打卡记录", code=404)

    record.stress_score = body.stress_score
    record.mood_tag = body.mood_tag.strip()
    record.energy_score = body.energy_score
    record.somatic_symptoms_json = [s.strip() for s in body.somatic_symptoms if s and s.strip()]
    record.trigger_event = (body.trigger_event or "").strip() or None
    record.mood_diary = (body.mood_diary or "").strip() or None
    await db.commit()
    await db.refresh(record)
    return ok(data=_serialize_checkin(record), message="压力记录已修改")


@router.delete("/{checkin_id}", summary="删除本人指定压力状态记录")
async def delete_checkin(
    checkin_id: int,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """逻辑删除本人打卡记录。"""
    record = (
        await db.execute(
            select(DailyCheckin).where(
                DailyCheckin.id == checkin_id,
                DailyCheckin.user_id == current_user.id,
                DailyCheckin.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise BusinessException("未找到该打卡记录", code=404)

    record.is_deleted = 1
    await db.commit()
    return ok(message="记录已删除")
