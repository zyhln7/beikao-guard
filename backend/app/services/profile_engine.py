"""
五维压力画像实时构建引擎、动态标签匹配器与滑动时间窗口预警规则引擎。

核心设计原则：
1. 纯函数层：无数据库依赖，支持在线沙盒试算与完整单元测试；
2. 异步编排层：从数据库聚合量表、打卡、作息与模考数据，自动写入当日画像快照，
   并联动生成预警工单（防重复刷单）与温和关爱消息；
3. 评分模型表暂不可用时自动使用内置默认权重兜底，确保平滑升级兼容。
"""

import logging
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    AssessmentRecord,
    DailyCheckin,
    NotificationMessage,
    ScoringModelConfig,
    StressTag,
    StudySleepLog,
    SysUser,
    UserStressProfile,
    WarningRule,
    WarningTicket,
)
from app.services.assessment_service import CRISIS_HOTLINE_TIP

logger = logging.getLogger(__name__)

# 默认评分模型兜底权重（当数据库尚未写入配置表记录时启用）
DEFAULT_MODEL: dict[str, Any] = {
    "model_code": "DEFAULT_PROFILE_MODEL",
    "model_name": "考公考研五维加权融合压力模型 v1.0",
    "weight_load": 0.25,
    "weight_time": 0.25,
    "weight_efficacy": 0.20,
    "weight_soma": 0.15,
    "weight_support": 0.15,
    "scale_blend_ratio": 0.55,
    "behavior_blend_ratio": 0.45,
    "formula_note": (
        "综合压力指数 = w_load*学业负荷 + w_time*时间焦虑 + w_efficacy*(100-自我效能) "
        "+ w_soma*躯体症状 + w_support*(100-社会支持)，五维分值由主观量表与近7天打卡/作息/模考行为加权融合。"
    ),
}

DEFAULT_WARNING_RULES: list[dict[str, Any]] = [
    {
        "rule_code": "RULE_GREEN_NORMAL",
        "rule_name": "绿色正常常态守护",
        "warning_level": 0,
        "score_min": 0.0,
        "score_max": 60.0,
        "window_days": 7,
        "consecutive_days": 0,
        "is_veto_rule": 0,
        "condition_json": {},
        "auto_action": "常态化鼓励与方法推荐",
        "care_message_template": "你最近的备考状态整体稳健，记得保持规律睡眠与适度拉伸。",
    },
    {
        "rule_code": "RULE_YELLOW_MILD",
        "rule_name": "黄色轻度关注预警",
        "warning_level": 1,
        "score_min": 60.0,
        "score_max": 75.0,
        "window_days": 7,
        "consecutive_days": 3,
        "is_veto_rule": 0,
        "condition_json": {"rise_days_gte": 3},
        "auto_action": "站内关怀提醒并推送正念减压课程",
        "care_message_template": "最近几天压力感略微上升，不妨试试 5 分钟呼吸放松练习给自己充充电。",
    },
    {
        "rule_code": "RULE_ORANGE_MODERATE",
        "rule_name": "橙色中度干预预警",
        "warning_level": 2,
        "score_min": 75.0,
        "score_max": 85.0,
        "window_days": 7,
        "consecutive_days": 5,
        "is_veto_rule": 0,
        "condition_json": {"sleep_abnormal_days_gte": 4},
        "auto_action": "自动生成预警工单并引导预约咨询师",
        "care_message_template": "系统觉察到你近期负荷较大，不需要独自硬扛，随时可以预约心理咨询师聊聊。",
    },
    {
        "rule_code": "RULE_RED_CRISIS",
        "rule_name": "红色高危危机熔断",
        "warning_level": 3,
        "score_min": 85.0,
        "score_max": 100.0,
        "window_days": 7,
        "consecutive_days": 0,
        "is_veto_rule": 1,
        "condition_json": {"crisis_item_override": True},
        "auto_action": "一票否决置顶派单、展示援助热线并启动转介评估",
        "care_message_template": CRISIS_HOTLINE_TIP,
    },
]


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, value)), 2)


def compute_overall_score(
    dims: dict[str, float],
    model: dict[str, Any],
) -> float:
    """按五维权重计算综合压力指数（0-100，逆向维度自动用 100 - 原值转换）。"""
    score = (
        float(model["weight_load"]) * float(dims["dim_academic_load"])
        + float(model["weight_time"]) * float(dims["dim_time_anxiety"])
        + float(model["weight_efficacy"]) * (100.0 - float(dims["dim_self_efficacy"]))
        + float(model["weight_soma"]) * float(dims["dim_somatic_symptom"])
        + float(model["weight_support"]) * (100.0 - float(dims["dim_social_support"]))
    )
    return _clamp(score)


def count_consecutive_rise_days(stress_scores_asc: list[int]) -> int:
    """计算时间序列末尾连续严格上升的天数（含当日差分 > 0 计数 + 1）。"""
    if len(stress_scores_asc) < 2:
        return 0
    rise_steps = 0
    for idx in range(len(stress_scores_asc) - 1, 0, -1):
        if stress_scores_asc[idx] > stress_scores_asc[idx - 1]:
            rise_steps += 1
        else:
            break
    return rise_steps + 1 if rise_steps > 0 else 0


def compute_five_dimensions_pure(
    *,
    scale_dim_avg: dict[str, float],
    recent_checkins: list[dict[str, Any]],
    recent_study_logs: list[dict[str, Any]],
    prep_stage: str | None,
    model: dict[str, Any],
) -> tuple[dict[str, float], dict[str, Any]]:
    """
    融合主观量表得分与近 7 天客观行为数据，计算五维雷达图得分与画像特征指标。
    """
    scale_ratio = float(model.get("scale_blend_ratio", 0.55))
    behav_ratio = float(model.get("behavior_blend_ratio", 0.45))

    # 1. 提取主观量表基准分（若暂无对应量表则用中性默认值 50）
    s_load = float(scale_dim_avg.get("academic_load", 50.0))
    s_time = float(scale_dim_avg.get("time_anxiety", 50.0))
    s_eff = float(scale_dim_avg.get("self_efficacy", 55.0))
    s_soma = float(scale_dim_avg.get("somatic_symptom", 40.0))
    s_sup = float(scale_dim_avg.get("social_support", 60.0))

    # 2. 提取打卡行为指标（最近 7 天）
    c_scores = [int(c["stress_score"]) for c in recent_checkins]
    e_scores = [int(c.get("energy_score", 5)) for c in recent_checkins]
    avg_stress_pct = (sum(c_scores) / len(c_scores) * 10.0) if c_scores else 50.0
    avg_energy_pct = (sum(e_scores) / len(e_scores) * 10.0) if e_scores else 55.0
    all_symptoms: list[str] = []
    for c in recent_checkins:
        all_symptoms.extend(c.get("somatic_symptoms") or [])
    symptom_freq = len(all_symptoms)

    # 3. 提取学习、睡眠与模考指标（最近 7 天）
    avg_study = (
        sum(float(s["study_hours"]) for s in recent_study_logs) / len(recent_study_logs)
        if recent_study_logs
        else 7.5
    )
    avg_sleep = (
        sum(float(s["sleep_hours"]) for s in recent_study_logs) / len(recent_study_logs)
        if recent_study_logs
        else 7.0
    )
    avg_reg = (
        sum(float(s["regularity_score"]) for s in recent_study_logs) / len(recent_study_logs)
        if recent_study_logs
        else 70.0
    )
    sleep_abnormal_days = sum(1 for s in recent_study_logs if float(s["sleep_hours"]) < 6.0)
    mock_deltas = [float(s["mock_delta"]) for s in recent_study_logs if s.get("mock_delta") is not None]
    latest_mock_delta = mock_deltas[-1] if mock_deltas else None

    # 4. 计算行为侧五维映射（0-100）
    b_load = _clamp(min(100.0, (avg_study / 13.0) * 85.0) * 0.65 + avg_stress_pct * 0.35)
    stage_bonus = 15.0 if prep_stage == "sprint" else (6.0 if prep_stage == "mid" else -6.0)
    b_time = _clamp(avg_stress_pct * 0.8 + stage_bonus)
    mock_eff_adjust = max(-15.0, min(10.0, (latest_mock_delta or 0.0) * 0.8))
    b_eff = _clamp(avg_energy_pct * 0.7 + avg_reg * 0.3 + mock_eff_adjust)
    sleep_penalty = max(0.0, (7.5 - avg_sleep) * 18.0)
    b_soma = _clamp(sleep_penalty + min(45.0, symptom_freq * 9.0))
    b_sup = _clamp(68.0 - (avg_stress_pct - 50.0) * 0.45 - (10.0 if avg_study >= 11.5 else 0.0))

    # 5. 无对应数据时动态调整融合权，避免单边失真
    has_scale = bool(scale_dim_avg)
    has_behav = bool(recent_checkins or recent_study_logs)
    if has_scale and not has_behav:
        w_s, w_b = 1.0, 0.0
    elif has_behav and not has_scale:
        w_s, w_b = 0.0, 1.0
    else:
        total_ratio = (scale_ratio + behav_ratio) or 1.0
        w_s, w_b = scale_ratio / total_ratio, behav_ratio / total_ratio

    dims = {
        "dim_academic_load": _clamp(s_load * w_s + b_load * w_b),
        "dim_time_anxiety": _clamp(s_time * w_s + b_time * w_b),
        "dim_self_efficacy": _clamp(s_eff * w_s + b_eff * w_b),
        "dim_somatic_symptom": _clamp(s_soma * w_s + b_soma * w_b),
        "dim_social_support": _clamp(s_sup * w_s + b_sup * w_b),
    }

    metrics = {
        "avg_study_hours": round(avg_study, 1),
        "avg_sleep_hours": round(avg_sleep, 1),
        "avg_regularity": round(avg_reg, 1),
        "sleep_abnormal_days": sleep_abnormal_days,
        "consecutive_rise_days": count_consecutive_rise_days(c_scores),
        "latest_mock_delta": latest_mock_delta,
        "somatic_symptoms_set": list(set(all_symptoms)),
        "prep_stage": prep_stage or "early",
    }
    return dims, metrics


def evaluate_tags_pure(
    dims: dict[str, float],
    overall_score: float,
    metrics: dict[str, Any],
    crisis_triggered: bool,
    tag_rules: list[dict[str, Any]],
) -> list[str]:
    """根据 `stress_tag.rule_json` 动态匹配画像标签名称列表。"""
    matched: list[str] = []
    for tag in tag_rules:
        if int(tag.get("is_enabled", 1)) != 1:
            continue
        cond = tag.get("rule_json") or {}
        if not isinstance(cond, dict) or not cond:
            continue

        hit = True
        for key, expected in cond.items():
            if key == "dim_academic_load_gte" and dims["dim_academic_load"] < float(expected):
                hit = False
            elif key == "dim_time_anxiety_gte" and dims["dim_time_anxiety"] < float(expected):
                hit = False
            elif key == "dim_self_efficacy_lte" and dims["dim_self_efficacy"] > float(expected):
                hit = False
            elif key == "dim_social_support_lte" and dims["dim_social_support"] > float(expected):
                hit = False
            elif key == "dim_somatic_symptom_gte" and dims["dim_somatic_symptom"] < float(expected):
                hit = False
            elif key == "study_hours_gte" and float(metrics["avg_study_hours"]) < float(expected):
                hit = False
            elif key == "sleep_hours_lte" and float(metrics["avg_sleep_hours"]) > float(expected):
                hit = False
            elif key == "regularity_score_gte" and float(metrics["avg_regularity"]) < float(expected):
                hit = False
            elif key == "prep_stage" and metrics["prep_stage"] != str(expected):
                hit = False
            elif key == "somatic" and str(expected) not in metrics["somatic_symptoms_set"]:
                hit = False
            elif key == "mock_delta_lte":
                delta = metrics.get("latest_mock_delta")
                if delta is None or float(delta) > float(expected):
                    hit = False
            elif key == "consecutive_rise_days" and int(metrics["consecutive_rise_days"]) < int(expected):
                hit = False
            elif key == "overall_score_lt" and overall_score >= float(expected):
                hit = False
            elif key == "crisis_item_triggered" and bool(expected) != crisis_triggered:
                hit = False

        if hit:
            matched.append(str(tag["tag_name"]))

    return matched


def evaluate_warning_level_pure(
    *,
    overall_score: float,
    consecutive_rise_days: int,
    sleep_abnormal_days: int,
    crisis_triggered: bool,
    warning_rules: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    结合多级综合压力指数阈值、滑动时间窗口异常天数与一票否决规则，判定预警等级。
    """
    enabled_rules = [r for r in warning_rules if int(r.get("is_enabled", 1)) == 1]
    if not enabled_rules:
        enabled_rules = DEFAULT_WARNING_RULES

    # 1. 若命中危机一票否决项，直接取最高等级的否决规则
    if crisis_triggered:
        veto = sorted(
            [r for r in enabled_rules if int(r.get("is_veto_rule", 0)) == 1],
            key=lambda x: int(x["warning_level"]),
            reverse=True,
        )
        chosen = veto[0] if veto else DEFAULT_WARNING_RULES[-1]
        return {
            "warning_level": 3,
            "rule_name": chosen["rule_name"],
            "auto_action": chosen["auto_action"],
            "care_message": chosen["care_message_template"],
            "reason": "量表安全筛查项命中危机一票否决保护规则",
        }

    # 2. 按综合压力指数匹配区间规则
    chosen_rule: dict[str, Any] | None = None
    reason = f"综合压力指数为 {overall_score} 分"
    for rule in sorted(enabled_rules, key=lambda x: int(x["warning_level"]), reverse=True):
        s_min = float(rule["score_min"])
        s_max = float(rule["score_max"])
        lvl = int(rule["warning_level"])
        # 最高级包含上限，其余区间采用 [min, max)
        in_range = (s_min <= overall_score <= s_max) if lvl == 3 else (s_min <= overall_score < s_max)
        if in_range:
            chosen_rule = rule
            break

    # 3. 叠加滑动时间窗口异常规则（只升不降，早发现潜在爬坡）
    for rule in sorted(enabled_rules, key=lambda x: int(x["warning_level"]), reverse=True):
        cond = rule.get("condition_json") or {}
        consec_cfg = int(rule.get("consecutive_days", 0))
        sleep_cfg = int(cond.get("sleep_abnormal_days_gte", 0)) if isinstance(cond, dict) else 0
        rise_cfg = int(cond.get("rise_days_gte", 0)) if isinstance(cond, dict) else 0

        triggered_window = False
        window_reason = ""
        if rise_cfg > 0 and consecutive_rise_days >= rise_cfg:
            triggered_window = True
            window_reason = f"滑动窗口内主观压力分连续上升 {consecutive_rise_days} 天"
        elif consec_cfg > 0 and consecutive_rise_days >= consec_cfg and int(rule["warning_level"]) == 1:
            triggered_window = True
            window_reason = f"连续 {consecutive_rise_days} 天出现压力上升趋势"
        elif sleep_cfg > 0 and sleep_abnormal_days >= sleep_cfg:
            triggered_window = True
            window_reason = f"滑动窗口内出现 {sleep_abnormal_days} 天睡眠不足异常（<6小时）"

        if triggered_window and (
            chosen_rule is None or int(rule["warning_level"]) > int(chosen_rule["warning_level"])
        ):
            chosen_rule = rule
            reason = f"{window_reason}（综合指数 {overall_score} 分）"
            break

    if chosen_rule is None:
        chosen_rule = sorted(enabled_rules, key=lambda x: int(x["warning_level"]))[0]

    return {
        "warning_level": int(chosen_rule["warning_level"]),
        "rule_name": chosen_rule["rule_name"],
        "auto_action": chosen_rule["auto_action"],
        "care_message": chosen_rule["care_message_template"],
        "reason": reason,
    }


def build_actionable_suggestions(
    dims: dict[str, float],
    warning_level: int,
    crisis_triggered: bool,
) -> list[str]:
    """根据五维得分与预警等级生成温和、具体、可执行的调适行动建议清单。"""
    tips: list[str] = []
    if crisis_triggered or warning_level >= 3:
        tips.append("优先保障当下安全：请联系学校心理咨询师、信任的亲友，或拨打 24 小时免费援助热线 12356 / 400-161-9995。")
    if dims["dim_academic_load"] >= 70:
        tips.append("精简每日任务清单：只保留 3 件最关键复习目标，给大脑留出 15 分钟无屏幕休息间隔。")
    if dims["dim_time_anxiety"] >= 70:
        tips.append("切分倒计时焦灼：把“还有几天考试”替换为“今天下午专注做好 2 道大题”，减少群聊横向比较。")
    if dims["dim_somatic_symptom"] >= 65:
        tips.append("睡前身体降温练习：睡前 30 分钟放下手机，做 4 轮 4-7-8 腹式呼吸或渐进式肌肉放松（PMR）。")
    if dims["dim_self_efficacy"] <= 45:
        tips.append("记录微小掌控感：每晚睡前写下 2 件今天确实完成的小事，温柔修正“全盘否定”的念头。")
    if dims["dim_social_support"] <= 45:
        tips.append("建立低耗社交联结：每天花 10 分钟和家人或研友聊点轻松生活小事，不必独自扛下压力。")
    if not tips:
        tips.append("继续保持稳健作息：规律饮水、适度散步与每周一次阶段复盘，就是最持久的备考保护力。")
    return tips[:5]


def build_profile_summary(
    dims: dict[str, float],
    overall_score: float,
    warning_level: int,
    tags: list[str],
) -> str:
    """生成客观、温和、非评判性的画像综合解读摘要。"""
    if warning_level == 3:
        return (
            f"当前综合压力指数为 {overall_score:.1f} 分，系统监测到显著紧绷或安全筛查信号。"
            "此刻最重要的是先照顾好自己，请及时联系心理咨询师或拨打 12356 获取陪伴与支持。"
        )
    if warning_level == 2:
        tag_text = f"（关联标签：{'、'.join(tags[:3])}）" if tags else ""
        return (
            f"当前综合压力指数为 {overall_score:.1f} 分{tag_text}，近期负荷已达到中等预警区间。"
            "建议适度放缓刷题强度，可预约咨询师进行一次支持性梳理。"
        )
    if warning_level == 1:
        return (
            f"当前综合压力指数为 {overall_score:.1f} 分，呈现轻度波动关注信号。"
            f"学业负荷（{dims['dim_academic_load']:.0f}）与时间焦虑（{dims['dim_time_anxiety']:.0f}）可适度配合呼吸放松调节。"
        )
    return (
        f"当前综合压力指数为 {overall_score:.1f} 分，整体心理与作息状态较为平稳。"
        "继续维持健康节奏，定期复测即可。"
    )


async def load_active_scoring_model(db: AsyncSession) -> dict[str, Any]:
    """加载当前启用的评分模型配置；表不存在或未配置时自动返回默认兜底配置。"""
    try:
        row = (
            await db.execute(
                select(ScoringModelConfig)
                .where(ScoringModelConfig.is_active == 1, ScoringModelConfig.is_deleted == 0)
                .order_by(desc(ScoringModelConfig.id))
                .limit(1)
            )
        ).scalar_one_or_none()
        if row:
            return {
                "id": row.id,
                "model_code": row.model_code,
                "model_name": row.model_name,
                "weight_load": float(row.weight_load),
                "weight_time": float(row.weight_time),
                "weight_efficacy": float(row.weight_efficacy),
                "weight_soma": float(row.weight_soma),
                "weight_support": float(row.weight_support),
                "scale_blend_ratio": float(row.scale_blend_ratio),
                "behavior_blend_ratio": float(row.behavior_blend_ratio),
                "formula_note": row.formula_note or DEFAULT_MODEL["formula_note"],
            }
    except Exception as exc:
        logger.warning("读取评分模型配置失败，已启用默认权重兜底 | 原因=%s", exc)
    return dict(DEFAULT_MODEL)


async def recompute_user_profile(
    db: AsyncSession,
    user: SysUser,
    *,
    trigger_source: str = "manual_recompute",
    create_ticket_if_needed: bool = True,
) -> dict[str, Any]:
    """
    实时重算指定考生的今日五维压力画像快照、匹配动态标签并判定分级预警。
    """
    model = await load_active_scoring_model(db)

    # 读取近 30 天内最近一次各维度量表得分
    since_30 = datetime.now() - timedelta(days=30)
    assessments = (
        await db.execute(
            select(AssessmentRecord)
            .where(
                AssessmentRecord.user_id == user.id,
                AssessmentRecord.is_deleted == 0,
                AssessmentRecord.created_at >= since_30,
            )
            .order_by(desc(AssessmentRecord.created_at))
        )
    ).scalars().all()

    dim_buckets: dict[str, list[float]] = {}
    crisis_triggered = False
    for rec in assessments:
        if rec.crisis_triggered == 1:
            crisis_triggered = True
        for k, v in (rec.dimension_scores_json or {}).items():
            dim_buckets.setdefault(k, []).append(float(v))
    scale_dim_avg = {k: sum(vals) / len(vals) for k, vals in dim_buckets.items() if vals}

    # 读取近 7 天打卡与作息数据
    since_7 = date.today() - timedelta(days=7)
    checkins = list(
        reversed(
            (
                await db.execute(
                    select(DailyCheckin)
                    .where(
                        DailyCheckin.user_id == user.id,
                        DailyCheckin.is_deleted == 0,
                        DailyCheckin.checkin_date >= since_7,
                    )
                    .order_by(desc(DailyCheckin.checkin_date))
                    .limit(7)
                )
            ).scalars().all()
        )
    )
    study_logs = list(
        reversed(
            (
                await db.execute(
                    select(StudySleepLog)
                    .where(
                        StudySleepLog.user_id == user.id,
                        StudySleepLog.is_deleted == 0,
                        StudySleepLog.log_date >= since_7,
                    )
                    .order_by(desc(StudySleepLog.log_date))
                    .limit(7)
                )
            ).scalars().all()
        )
    )

    dims, metrics = compute_five_dimensions_pure(
        scale_dim_avg=scale_dim_avg,
        recent_checkins=[
            {
                "stress_score": c.stress_score,
                "energy_score": c.energy_score,
                "somatic_symptoms": c.somatic_symptoms_json or [],
            }
            for c in checkins
        ],
        recent_study_logs=[
            {
                "study_hours": float(s.study_hours),
                "sleep_hours": float(s.sleep_hours),
                "regularity_score": s.regularity_score,
                "mock_delta": float(s.mock_delta) if s.mock_delta is not None else None,
            }
            for s in study_logs
        ],
        prep_stage=user.prep_stage,
        model=model,
    )

    overall_score = compute_overall_score(dims, model)

    tag_rows = (
        await db.execute(
            select(StressTag).where(StressTag.is_enabled == 1, StressTag.is_deleted == 0)
        )
    ).scalars().all()
    matched_tags = evaluate_tags_pure(
        dims,
        overall_score,
        metrics,
        crisis_triggered,
        [
            {
                "tag_name": t.tag_name,
                "is_enabled": t.is_enabled,
                "rule_json": t.rule_json,
            }
            for t in tag_rows
        ],
    )

    rule_rows = (
        await db.execute(
            select(WarningRule).where(WarningRule.is_enabled == 1, WarningRule.is_deleted == 0)
        )
    ).scalars().all()
    warning_eval = evaluate_warning_level_pure(
        overall_score=overall_score,
        consecutive_rise_days=metrics["consecutive_rise_days"],
        sleep_abnormal_days=metrics["sleep_abnormal_days"],
        crisis_triggered=crisis_triggered,
        warning_rules=[
            {
                "rule_name": r.rule_name,
                "warning_level": r.warning_level,
                "score_min": float(r.score_min),
                "score_max": float(r.score_max),
                "window_days": r.window_days,
                "consecutive_days": r.consecutive_days,
                "is_veto_rule": r.is_veto_rule,
                "condition_json": r.condition_json,
                "auto_action": r.auto_action,
                "care_message_template": r.care_message_template,
                "is_enabled": r.is_enabled,
            }
            for r in rule_rows
        ],
    )

    summary_note = build_profile_summary(
        dims, overall_score, warning_eval["warning_level"], matched_tags
    )
    today = date.today()
    snapshot = (
        await db.execute(
            select(UserStressProfile).where(
                UserStressProfile.user_id == user.id,
                UserStressProfile.snapshot_date == today,
            )
        )
    ).scalar_one_or_none()

    if snapshot:
        snapshot.dim_academic_load = Decimal(str(dims["dim_academic_load"]))
        snapshot.dim_time_anxiety = Decimal(str(dims["dim_time_anxiety"]))
        snapshot.dim_self_efficacy = Decimal(str(dims["dim_self_efficacy"]))
        snapshot.dim_somatic_symptom = Decimal(str(dims["dim_somatic_symptom"]))
        snapshot.dim_social_support = Decimal(str(dims["dim_social_support"]))
        snapshot.overall_score = Decimal(str(overall_score))
        snapshot.warning_level = warning_eval["warning_level"]
        snapshot.matched_tags_json = matched_tags
        snapshot.summary_note = summary_note
        snapshot.is_deleted = 0
    else:
        snapshot = UserStressProfile(
            user_id=user.id,
            snapshot_date=today,
            dim_academic_load=Decimal(str(dims["dim_academic_load"])),
            dim_time_anxiety=Decimal(str(dims["dim_time_anxiety"])),
            dim_self_efficacy=Decimal(str(dims["dim_self_efficacy"])),
            dim_somatic_symptom=Decimal(str(dims["dim_somatic_symptom"])),
            dim_social_support=Decimal(str(dims["dim_social_support"])),
            overall_score=Decimal(str(overall_score)),
            warning_level=warning_eval["warning_level"],
            matched_tags_json=matched_tags,
            summary_note=summary_note,
        )
        db.add(snapshot)

    # 若达到橙/红且今日尚未存在同级工单，自动生成（避免频繁重算刷单）
    if create_ticket_if_needed and warning_eval["warning_level"] >= 2:
        today_start = datetime.combine(today, datetime.min.time())
        dup_ticket = (
            await db.execute(
                select(WarningTicket.id).where(
                    WarningTicket.student_id == user.id,
                    WarningTicket.warning_level >= warning_eval["warning_level"],
                    WarningTicket.created_at >= today_start,
                    WarningTicket.is_deleted == 0,
                )
            )
        ).first()
        if not dup_ticket:
            stamp = datetime.now().strftime("%Y%m%d%H%M%S")
            due = datetime.now() + timedelta(hours=2 if warning_eval["warning_level"] >= 3 else 24)
            db.add(
                WarningTicket(
                    ticket_no=f"WT{stamp}{secrets.randbelow(900) + 100}",
                    student_id=user.id,
                    warning_level=warning_eval["warning_level"],
                    trigger_source=trigger_source if trigger_source in ("assessment", "checkin_window", "crisis_item") else "checkin_window",
                    trigger_reason=warning_eval["reason"],
                    trigger_score=Decimal(str(overall_score)),
                    status=0,
                    priority=4 if warning_eval["warning_level"] >= 3 else 3,
                    due_at=due,
                )
            )
            db.add(
                NotificationMessage(
                    user_id=user.id,
                    msg_type="warning_care",
                    title=f"压力画像提醒：{warning_eval['rule_name']}",
                    content=warning_eval["care_message"],
                    is_read=0,
                    related_biz_type="user_stress_profile",
                )
            )

    await db.commit()
    await db.refresh(snapshot)

    return {
        "snapshot_date": str(snapshot.snapshot_date),
        "overall_score": float(snapshot.overall_score),
        "warning_level": snapshot.warning_level,
        "matched_tags": matched_tags,
        "summary_note": summary_note,
        "warning_eval": warning_eval,
        "dimensions": dims,
    }
