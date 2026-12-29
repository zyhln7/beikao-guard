"""预警工单流转状态机与排班防冲突校验单元测试。"""

import pytest

from app.core.exceptions import BusinessException
from app.services.workflow_service import (
    compute_schedule_status,
    is_time_overlap,
    validate_schedule_time_range,
    validate_ticket_transition,
)


def test_ticket_state_machine_valid_and_invalid() -> None:
    """验证标准闭环流转与终态禁止回退规则。"""
    validate_ticket_transition(0, 1)  # 待派发 -> 待认领
    validate_ticket_transition(1, 2)  # 待认领 -> 干预中
    validate_ticket_transition(2, 3)  # 干预中 -> 待回访
    validate_ticket_transition(3, 4)  # 待回访 -> 已降级
    validate_ticket_transition(3, 5)  # 待回访 -> 已结案
    validate_ticket_transition(0, 6)  # 高危待派发 -> 直转介

    with pytest.raises(BusinessException):
        validate_ticket_transition(5, 2)  # 已结案终态禁止回退

    with pytest.raises(BusinessException):
        validate_ticket_transition(6, 1)  # 已转介终态禁止回退


def test_schedule_overlap_detection() -> None:
    """验证排班时段重叠校验（边界相邻不视为重叠）。"""
    assert is_time_overlap("09:00", "10:00", "09:30", "10:30") is True
    assert is_time_overlap("09:00", "11:00", "09:30", "10:00") is True
    assert is_time_overlap("09:00", "10:00", "10:00", "11:00") is False
    assert is_time_overlap("14:00", "15:00", "16:00", "17:00") is False

    with pytest.raises(BusinessException):
        validate_schedule_time_range("15:00", "14:00")


def test_schedule_quota_status() -> None:
    """验证名额状态自动计算。"""
    assert compute_schedule_status(0, 2) == 1
    assert compute_schedule_status(2, 2) == 2
    assert compute_schedule_status(0, 2, disabled=True) == 0
