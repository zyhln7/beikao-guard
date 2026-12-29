"""量表计分、危机筛查、作息规律度估算与 CSV 解析单元测试。"""

import pytest

from app.api.v1.student_study_logs import parse_study_csv_rows
from app.core.exceptions import BusinessException
from app.services.assessment_service import (
    estimate_sleep_regularity,
    increment_version_string,
    score_assessment_pure,
)


def _sample_pss_questions() -> list[dict]:
    opts = [{"label": str(i), "score": i} for i in range(5)]
    return [
        {"question_no": 1, "dimension": "time", "options_json": opts, "is_reverse": 0, "is_crisis_item": 0},
        {"question_no": 2, "dimension": "efficacy", "options_json": opts, "is_reverse": 1, "is_crisis_item": 0},
    ]


def test_reverse_scoring_and_norm_match() -> None:
    """验证反向计分转换及常模区间匹配准确性。"""
    questions = _sample_pss_questions()
    norms = [
        {"level_name": "平稳", "min_score": 0, "max_score": 3, "warning_level": 0, "interpretation": "良好", "suggestion": "保持"},
        {"level_name": "偏高", "min_score": 4, "max_score": 8, "warning_level": 2, "interpretation": "注意", "suggestion": "休息"},
    ]
    # 第1题原始分 2（正向=2），第2题原始分 0（反向=4-0=4），总分=6
    result = score_assessment_pure(questions, norms, {"1": 2, "2": 0})
    assert result["total_score"] == 6
    assert result["warning_level"] == 2
    assert result["crisis_triggered"] == 0
    assert result["dimension_scores"]["time_anxiety"] == 50.0
    assert result["dimension_scores"]["self_efficacy"] == 0.0


def test_crisis_item_veto_upgrade() -> None:
    """验证危机筛查项（如 PHQ-9 第9题）命中后强制升级为红色预警。"""
    opts = [{"label": str(i), "score": i} for i in range(4)]
    questions = [
        {"question_no": 1, "dimension": "load", "options_json": opts, "is_reverse": 0, "is_crisis_item": 0},
        {"question_no": 9, "dimension": "support", "options_json": opts, "is_reverse": 0, "is_crisis_item": 1, "crisis_threshold": 1},
    ]
    norms = [
        {"level_name": "正常", "min_score": 0, "max_score": 4, "warning_level": 0, "interpretation": "平稳", "suggestion": "保持"},
    ]
    res = score_assessment_pure(questions, norms, {"1": 0, "9": 1})
    assert res["total_score"] == 1
    assert res["crisis_triggered"] == 1
    assert res["warning_level"] == 3
    assert "12356" in res["advice_text"]


def test_missing_answer_blocked() -> None:
    """验证存在未作答题目时拦截提交。"""
    with pytest.raises(BusinessException) as exc:
        score_assessment_pure(_sample_pss_questions(), [], {"1": 2})
    assert "未作答" in exc.value.message


def test_regularity_and_version_helpers() -> None:
    """验证作息规律度估算与版本号递增工具。"""
    assert estimate_sleep_regularity(7.5, "23:00") >= 90
    assert estimate_sleep_regularity(4.0, "02:30") < 40
    assert increment_version_string("1.0") == "1.1"
    assert increment_version_string("2.9") == "2.10"


def test_parse_study_csv_rows() -> None:
    """验证 CSV 批量导入逐行校验与错误回显。"""
    csv_text = (
        "日期,学习时长,睡眠时长,就寝,起床,规律度,科目,得分,波动\n"
        "2026-12-20,8.5,7.0,23:30,06:30,85,行测,70.5,2.5\n"
        "bad-date,26,-1,99:00,06:30,120,,600,abc\n"
    )
    valid, errors = parse_study_csv_rows(csv_text)
    assert len(valid) == 1
    assert valid[0]["study_hours"] == 8.5
    assert len(errors) == 1
    assert errors[0]["row"] == 3
    assert "日期格式" in errors[0]["reason"]
