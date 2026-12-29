"""
预警工单流转状态机与咨询师排班防冲突校验纯逻辑服务。

全部函数保持无数据库依赖，便于直接单元测试。
"""

from app.core.exceptions import BusinessException

# 标准闭环状态机：
# 0-待派发, 1-待认领, 2-干预中, 3-待回访, 4-已降级, 5-已结案, 6-已转介
ALLOWED_TICKET_TRANSITIONS: dict[int, set[int]] = {
    0: {1, 2, 6},
    1: {2, 6},
    2: {2, 3, 4, 5, 6},
    3: {2, 3, 4, 5, 6},
    4: {2, 5, 6},
    5: set(),  # 已结案为终态
    6: set(),  # 已转介为终态（后续在危机转介表中继续推进协同状态）
}

CONCLUSION_TO_TICKET_STATUS: dict[str, int] = {
    "continue": 3,   # 继续跟进 -> 待回访
    "downgrade": 4,  # 评估降级 -> 已降级
    "close": 5,      # 结案归档 -> 已结案
    "refer": 6,      # 转介上报 -> 已转介
}

APPOINTMENT_STATUS_LABELS: dict[int, str] = {
    0: "待确认",
    1: "已确认",
    2: "已完成",
    3: "已改期",
    4: "已取消",
}

REFERRAL_STATUS_LABELS: dict[int, str] = {
    0: "待上级审核",
    1: "协同处置中",
    2: "已完成转介",
    3: "已解除危机",
}


def validate_ticket_transition(current_status: int, target_status: int) -> None:
    """校验预警工单状态流转是否符合闭环状态机约束。"""
    allowed = ALLOWED_TICKET_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise BusinessException(
            f"工单当前状态（{current_status}）不允许流转至目标状态（{target_status}）",
            code=400,
        )


def _time_to_minutes(hhmm: str) -> int:
    """将 HH:mm 转为当天分钟数。"""
    hour_str, min_str = hhmm.strip().split(":")
    return int(hour_str) * 60 + int(min_str)


def is_time_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    """判定两个时间区间 [start_a, end_a) 与 [start_b, end_b) 是否存在重叠。"""
    a0, a1 = _time_to_minutes(start_a), _time_to_minutes(end_a)
    b0, b1 = _time_to_minutes(start_b), _time_to_minutes(end_b)
    return a0 < b1 and b0 < a1


def validate_schedule_time_range(start_time: str, end_time: str) -> None:
    """校验排班结束时间必须晚于开始时间。"""
    if _time_to_minutes(end_time) <= _time_to_minutes(start_time):
        raise BusinessException("排班结束时间必须晚于开始时间", code=400)


def compute_schedule_status(booked_count: int, max_quota: int, disabled: bool = False) -> int:
    """计算排班状态：0-关闭，1-开放预约，2-已约满。"""
    if disabled:
        return 0
    return 2 if booked_count >= max_quota else 1
