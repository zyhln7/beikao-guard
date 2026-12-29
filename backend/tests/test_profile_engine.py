"""五维压力画像建模引擎、动态标签匹配与滑动时间窗口预警单元测试。"""

from app.services.profile_engine import (
    DEFAULT_MODEL,
    DEFAULT_WARNING_RULES,
    build_actionable_suggestions,
    compute_five_dimensions_pure,
    compute_overall_score,
    count_consecutive_rise_days,
    evaluate_tags_pure,
    evaluate_warning_level_pure,
)


def test_overall_score_and_reverse_dimensions() -> None:
    """验证五维加权综合压力分计算及逆向维度转换（自我效能/社会支持）。"""
    dims_high_stress = {
        "dim_academic_load": 90.0,
        "dim_time_anxiety": 90.0,
        "dim_self_efficacy": 10.0,
        "dim_somatic_symptom": 90.0,
        "dim_social_support": 10.0,
    }
    assert compute_overall_score(dims_high_stress, DEFAULT_MODEL) == 90.0

    dims_healthy = {
        "dim_academic_load": 20.0,
        "dim_time_anxiety": 20.0,
        "dim_self_efficacy": 80.0,
        "dim_somatic_symptom": 20.0,
        "dim_social_support": 80.0,
    }
    assert compute_overall_score(dims_healthy, DEFAULT_MODEL) == 20.0


def test_consecutive_rise_days_and_window_warning() -> None:
    """验证连续上升天数统计与滑动窗口预警升级。"""
    assert count_consecutive_rise_days([4, 5, 6, 7]) == 4
    assert count_consecutive_rise_days([7, 6, 6]) == 0
    assert count_consecutive_rise_days([5]) == 0

    res = evaluate_warning_level_pure(
        overall_score=55.0,
        consecutive_rise_days=4,
        sleep_abnormal_days=0,
        crisis_triggered=False,
        warning_rules=DEFAULT_WARNING_RULES,
    )
    assert res["warning_level"] == 1
    assert "连续上升" in res["reason"]


def test_crisis_veto_in_profile_engine() -> None:
    """验证危机一票否决规则高于所有分值区间判定。"""
    res = evaluate_warning_level_pure(
        overall_score=35.0,
        consecutive_rise_days=0,
        sleep_abnormal_days=0,
        crisis_triggered=True,
        warning_rules=DEFAULT_WARNING_RULES,
    )
    assert res["warning_level"] == 3
    assert "一票否决" in res["reason"]


def test_compute_dimensions_and_tags() -> None:
    """验证多源主客观融合计算五维得分及动态标签命中。"""
    dims, metrics = compute_five_dimensions_pure(
        scale_dim_avg={"academic_load": 82, "time_anxiety": 85, "self_efficacy": 30, "somatic_symptom": 78, "social_support": 35},
        recent_checkins=[
            {"stress_score": 6, "energy_score": 5, "somatic_symptoms": ["失眠"]},
            {"stress_score": 7, "energy_score": 4, "somatic_symptoms": ["失眠"]},
            {"stress_score": 9, "energy_score": 3, "somatic_symptoms": ["失眠", "心悸"]},
        ],
        recent_study_logs=[
            {"study_hours": 12.0, "sleep_hours": 4.8, "regularity_score": 40, "mock_delta": -14.0}
        ],
        prep_stage="sprint",
        model=DEFAULT_MODEL,
    )
    overall = compute_overall_score(dims, DEFAULT_MODEL)
    tags = evaluate_tags_pure(
        dims,
        overall,
        metrics,
        crisis_triggered=False,
        tag_rules=[
            {"tag_name": "冲刺期时间焦虑", "is_enabled": 1, "rule_json": {"prep_stage": "sprint", "dim_time_anxiety_gte": 75}},
            {"tag_name": "躯体化失眠高发", "is_enabled": 1, "rule_json": {"sleep_hours_lte": 5.5, "somatic": "失眠"}},
            {"tag_name": "作息稳健型", "is_enabled": 1, "rule_json": {"regularity_score_gte": 80}},
        ],
    )
    assert "冲刺期时间焦虑" in tags
    assert "躯体化失眠高发" in tags
    assert "作息稳健型" not in tags
    tips = build_actionable_suggestions(dims, 2, False)
    assert len(tips) >= 2
