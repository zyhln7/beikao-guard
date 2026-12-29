"""
敏感数据脱敏与隐私授权动态过滤工具类。

严格落实系统已确认的脱敏基线：
1. 手机号码：保留前 3 位与后 4 位（示例：`138****1234`）；
2. 真实姓名：保留姓氏，其余字符替换为 `*`（单姓 `张*`，常见复姓 `欧阳*`）；
3. 电子邮箱：保留前缀首尾及域名，防止泄露完整个人联系信息；
4. 日记正文与量表作答明细：结合考生自主设置的隐私授权级别（`0-私密` / `1-预警触发可见` / `2-公开授权`）、
   当前查看者角色（本人/咨询师/管理员）与当前预警等级（橙色/红色触发授权解封）执行动态掩码。
"""

from typing import Any

# 常见中文复姓集合，用于姓名脱敏时准确保留姓氏
COMPOUND_SURNAMES: tuple[str, ...] = (
    "欧阳", "太史", "端木", "上官", "司马", "东方", "独孤", "南宫",
    "万俟", "闻人", "夏侯", "诸葛", "尉迟", "公羊", "赫连", "澹台",
    "皇甫", "宗政", "濮阳", "公冶", "太叔", "申屠", "公孙", "慕容",
    "仲孙", "钟离", "长孙", "宇文", "司徒", "鲜于", "司空", "令狐",
)

# 考试类型、备考阶段、预警等级、隐私授权等级简体中文语义映射
EXAM_TYPE_LABELS: dict[str, str] = {
    "civil_service": "考公",
    "postgraduate": "考研",
}

PREP_STAGE_LABELS: dict[str, str] = {
    "early": "早期准备",
    "mid": "中期复习",
    "sprint": "考前冲刺",
}

WARNING_LEVEL_LABELS: dict[int, str] = {
    0: "正常（绿）",
    1: "轻度关注（黄）",
    2: "中度预警（橙）",
    3: "高危危机（红）",
}

PRIVACY_LEVEL_LABELS: dict[int, str] = {
    0: "私密（仅本人可见，后台仅聚合脱敏统计）",
    1: "预警触发可见（橙/红预警时向责任咨询师开放）",
    2: "完全授权（咨询师可查阅明细以协助面谈）",
}

TICKET_STATUS_LABELS: dict[int, str] = {
    0: "待派发",
    1: "待认领",
    2: "干预中",
    3: "待回访",
    4: "已降级",
    5: "已结案",
    6: "已转介",
}


class DataDesensitizer:
    """数据动态脱敏与隐私可见性判定工具类。"""

    @staticmethod
    def mask_phone(phone: str | None) -> str:
        """手机号脱敏：保留前 3 位与后 4 位（示例：`138****1234`）。"""
        if not phone:
            return ""
        text = str(phone).strip()
        if len(text) >= 7:
            return f"{text[:3]}****{text[-4:]}"
        if len(text) >= 3:
            return f"{text[0]}***{text[-1]}"
        return "***"

    @staticmethod
    def mask_real_name(name: str | None) -> str:
        """姓名脱敏：保留姓氏（示例：`张明远` -> `张*`，`欧阳雪` -> `欧阳*`）。"""
        if not name:
            return ""
        text = str(name).strip()
        if len(text) <= 1:
            return text
        for surname in COMPOUND_SURNAMES:
            if text.startswith(surname) and len(text) > len(surname):
                return f"{surname}*"
        return f"{text[0]}*"

    @staticmethod
    def mask_email(email: str | None) -> str:
        """邮箱脱敏：保留用户名首字符与域名。"""
        if not email or "@" not in email:
            return ""
        local, domain = email.split("@", 1)
        if not local:
            return f"***@{domain}"
        return f"{local[0]}***@{domain}"

    @staticmethod
    def can_view_sensitive_detail(
        viewer_role: str,
        privacy_level: int,
        warning_level: int,
        is_owner: bool = False,
        is_assigned_counselor: bool = False,
    ) -> bool:
        """
        判定查看者是否有权查阅考生的心情日记正文与量表作答明细。

        规则说明：
        - 考生本人始终可查看自己的全部记录；
        - 管理员仅做宏观态势治理与策略审计，默认不直接明文查阅个人隐私日记/量表作答；
        - 咨询师视图严格联动考生隐私授权：
          * `privacy_level == 0`（私密）：禁止明文展示；
          * `privacy_level == 1`（预警触发可见）：仅当处于橙色(2)/红色(3)预警且为责任咨询师时解封；
          * `privacy_level == 2`（完全授权）：授权责任咨询师查看。
        """
        if is_owner:
            return True
        if viewer_role == "counselor" and is_assigned_counselor:
            if privacy_level == 2:
                return True
            if privacy_level == 1 and warning_level >= 2:
                return True
        return False

    @classmethod
    def mask_diary_text(
        cls,
        text: str | None,
        viewer_role: str,
        privacy_level: int,
        warning_level: int,
        is_owner: bool = False,
        is_assigned_counselor: bool = False,
    ) -> str:
        """按考生隐私授权与查看者权限动态返回日记正文或脱敏占位文案。"""
        if not text:
            return "暂无记录"
        allowed = cls.can_view_sensitive_detail(
            viewer_role=viewer_role,
            privacy_level=privacy_level,
            warning_level=warning_level,
            is_owner=is_owner,
            is_assigned_counselor=is_assigned_counselor,
        )
        if allowed:
            return text
        if privacy_level == 0:
            return "【考生设为私密，内容已脱敏隐藏】"
        if privacy_level == 1:
            return "【仅橙/红预警触发且指派后可见，当前已脱敏】"
        return "【未获查看授权，内容已脱敏隐藏】"

    @classmethod
    def mask_assessment_answers(
        cls,
        answers: dict[str, Any] | list[Any] | None,
        viewer_role: str,
        privacy_level: int,
        warning_level: int,
        is_owner: bool = False,
        is_assigned_counselor: bool = False,
    ) -> Any:
        """按考生隐私授权动态返回量表作答明细或脱敏摘要标识。"""
        if answers is None:
            return None
        allowed = cls.can_view_sensitive_detail(
            viewer_role=viewer_role,
            privacy_level=privacy_level,
            warning_level=warning_level,
            is_owner=is_owner,
            is_assigned_counselor=is_assigned_counselor,
        )
        if allowed:
            return answers
        return {"masked": True, "reason": "受考生隐私授权策略保护，原始作答明细已隐藏"}
