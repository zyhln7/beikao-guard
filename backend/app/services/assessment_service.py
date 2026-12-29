"""
心理量表计分、常模解读、危机筛查与作息规律度计算核心服务。

将核心计算逻辑抽离为纯函数，便于后续扩展压力画像引擎与编写零数据库依赖的单元测试。
"""

from decimal import Decimal
from typing import Any

from app.core.exceptions import BusinessException

# 维度中文名称映射（五维压力画像）
DIMENSION_LABELS: dict[str, str] = {
    "load": "学业负荷",
    "time": "时间焦虑",
    "efficacy": "自我效能",
    "soma": "躯体症状",
    "support": "社会支持",
}

DIMENSION_KEY_MAP: dict[str, str] = {
    "load": "academic_load",
    "time": "time_anxiety",
    "efficacy": "self_efficacy",
    "soma": "somatic_symptom",
    "support": "social_support",
}

# 全国援助热线标准提醒文案
CRISIS_HOTLINE_TIP = (
    "如果你此刻感到难以独自承受，请立即联系学校心理咨询师、信任的亲友，"
    "或拨打 24 小时免费心理援助热线：12356 / 希望24热线 400-161-9995。"
)


def calculate_scale_theoretical_bounds(questions: list[dict[str, Any]]) -> tuple[int, int]:
    """根据题目列表动态计算量表的理论最低总分与最高总分。"""
    min_total = 0
    max_total = 0
    for q in questions:
        options = q.get("options_json") or q.get("options") or []
        scores = [int(opt["score"]) for opt in options]
        if scores:
            min_total += min(scores)
            max_total += max(scores)
    return min_total, max_total


def score_assessment_pure(
    questions: list[dict[str, Any]],
    norm_rules: list[dict[str, Any]],
    answers: dict[str, int],
) -> dict[str, Any]:
    """
    执行心理量表纯函数评分与常模解读计算。

    规则：
    1. 全部题目必答，且分值必须在对应题目允许的选项分值范围内；
    2. 反向计分题按 `max_score + min_score - raw_score` 转换；
    3. 若命中任意危机筛查项（`is_crisis_item == 1` 且 `raw_score >= crisis_threshold`），
       触发一票否决：强制标记 `crisis_triggered = 1` 且 `warning_level = 3`；
    4. 同步计算五维百分制得分供压力画像雷达图参考。
    """
    if not questions:
        raise BusinessException("当前量表暂未配置题目，暂时无法作答提交", code=400)

    total_score = 0
    crisis_triggered = 0
    crisis_question_nos: list[int] = []
    dim_raw_sums: dict[str, int] = {}
    dim_max_sums: dict[str, int] = {}
    missing_nos: list[int] = []

    for q in sorted(questions, key=lambda item: item["question_no"]):
        q_no = int(q["question_no"])
        key = str(q_no)
        if key not in answers:
            missing_nos.append(q_no)
            continue

        raw_score = int(answers[key])
        options = q.get("options_json") or []
        valid_scores = [int(opt["score"]) for opt in options]
        if not valid_scores or raw_score not in valid_scores:
            raise BusinessException(f"第 {q_no} 题所选分值不合法，请重新作答", code=400)

        min_opt = min(valid_scores)
        max_opt = max(valid_scores)
        is_reverse = int(q.get("is_reverse", 0)) == 1
        final_score = (max_opt + min_opt - raw_score) if is_reverse else raw_score
        total_score += final_score

        # 危机筛查项严格依据原始选择分值判定
        if int(q.get("is_crisis_item", 0)) == 1:
            threshold = int(q.get("crisis_threshold") if q.get("crisis_threshold") is not None else 1)
            if raw_score >= threshold:
                crisis_triggered = 1
                crisis_question_nos.append(q_no)

        # 汇总各维度折算分（反向题已翻转，统一体现压力方向或按语义展示）
        dim = q.get("dimension") or "load"
        dim_raw_sums[dim] = dim_raw_sums.get(dim, 0) + final_score
        dim_max_sums[dim] = dim_max_sums.get(dim, 0) + max_opt

    if missing_nos:
        preview = "、".join(str(no) for no in missing_nos[:5])
        suffix = f" 等共 {len(missing_nos)} 题" if len(missing_nos) > 5 else ""
        raise BusinessException(f"请先完成全部题目再提交（未作答：第 {preview} 题{suffix}）", code=400)

    dimension_scores: dict[str, float] = {}
    for dim, max_sum in dim_max_sums.items():
        if max_sum <= 0:
            continue
        pct = round((dim_raw_sums[dim] / max_sum) * 100, 1)
        out_key = DIMENSION_KEY_MAP.get(dim, dim)
        # 自我效能与社会支持正向语义：反向展示为 100 - 压力折算值，便于与雷达图语义一致
        if dim in ("efficacy", "support"):
            dimension_scores[out_key] = round(max(0.0, 100.0 - pct), 1)
        else:
            dimension_scores[out_key] = pct

    # 匹配常模评分区间
    matched_rule: dict[str, Any] | None = None
    for rule in sorted(norm_rules, key=lambda r: (r["min_score"], r["max_score"])):
        if int(rule["min_score"]) <= total_score <= int(rule["max_score"]):
            matched_rule = rule
            break

    if matched_rule:
        level_name = str(matched_rule["level_name"])
        warning_level = int(matched_rule["warning_level"])
        report_summary = str(matched_rule["interpretation"])
        advice_text = str(matched_rule["suggestion"])
    else:
        level_name = "常规评估参考"
        warning_level = 0
        report_summary = f"本次量表计算总分为 {total_score} 分，暂未匹配到自定义常模区间。"
        advice_text = "建议结合近期睡眠与情绪变化规律复测，如有困扰可随时联系心理咨询师。"

    # 危机筛查一票否决升级
    if crisis_triggered == 1:
        warning_level = 3
        level_name = f"{level_name}（安全关爱重点提示）"
        report_summary = (
            f"检测到安全筛查项（第 {'、'.join(map(str, crisis_question_nos))} 题）存在困扰信号，"
            "系统已启动保护性高危关爱响应，你并不需要一个人承担这些感受。"
        )
        advice_text = CRISIS_HOTLINE_TIP

    return {
        "total_score": total_score,
        "dimension_scores": dimension_scores,
        "level_name": level_name,
        "warning_level": warning_level,
        "crisis_triggered": crisis_triggered,
        "report_summary": report_summary,
        "advice_text": advice_text,
    }


def estimate_sleep_regularity(sleep_hours: float, bed_time: str | None = None) -> int:
    """
    当考生未手动填写作息规律度评分时，根据睡眠时长与就寝时间自动估算（0-100）。
    """
    score = 80
    if 7.0 <= sleep_hours <= 8.5:
        score += 15
    elif 6.0 <= sleep_hours < 7.0 or 8.5 < sleep_hours <= 9.5:
        score += 0
    elif 5.0 <= sleep_hours < 6.0:
        score -= 18
    else:
        score -= 35

    if bed_time and ":" in bed_time:
        try:
            hour = int(bed_time.split(":")[0])
            if 22 <= hour <= 23:
                score += 5
            elif 0 <= hour < 1:
                score -= 8
            elif 1 <= hour < 5:
                score -= 22
        except ValueError:
            pass

    return max(10, min(100, int(score)))


def increment_version_string(version: str) -> str:
    """递增版本号（如 `1.0` -> `1.1`，非标准格式则追加 `.1`）。"""
    parts = version.strip().split(".")
    if len(parts) >= 2 and parts[-1].isdigit():
        parts[-1] = str(int(parts[-1]) + 1)
        return ".".join(parts)
    if version.strip().isdigit():
        return f"{int(version.strip()) + 1}.0"
    return f"{version.strip()}.1"


def safe_decimal(value: float | None) -> Decimal | None:
    """安全将浮点数保留 1 位小数转换为 Decimal。"""
    if value is None:
        return None
    return Decimal(str(round(value, 1)))
