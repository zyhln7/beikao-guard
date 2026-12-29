"""核心工具类单元测试（数据脱敏、隐私授权判定与密码哈希校验）。"""

from app.core.desensitize import DataDesensitizer
from app.core.security import hash_password_pbkdf2, verify_password


def test_mask_phone() -> None:
    """验证手机号保留前 3 后 4 脱敏规则。"""
    assert DataDesensitizer.mask_phone("13800138001") == "138****8001"
    assert DataDesensitizer.mask_phone("13800131234") == "138****1234"
    assert DataDesensitizer.mask_phone("") == ""


def test_mask_real_name() -> None:
    """验证单姓与常见复姓脱敏保留姓氏规则。"""
    assert DataDesensitizer.mask_real_name("张明远") == "张*"
    assert DataDesensitizer.mask_real_name("欧阳雪") == "欧阳*"
    assert DataDesensitizer.mask_real_name("李") == "李"


def test_privacy_visibility_rules() -> None:
    """验证三级隐私授权在咨询师/管理员/本人视角下的动态可见性。"""
    diary = "昨晚失眠到三点。"
    # 私密（0）：未授权咨询师不可见
    assert "脱敏" in DataDesensitizer.mask_diary_text(
        diary, viewer_role="counselor", privacy_level=0, warning_level=3, is_assigned_counselor=True
    )
    # 预警触发可见（1）：轻度预警不可见，橙色预警且责任咨询师可见
    assert "脱敏" in DataDesensitizer.mask_diary_text(
        diary, viewer_role="counselor", privacy_level=1, warning_level=1, is_assigned_counselor=True
    )
    assert DataDesensitizer.mask_diary_text(
        diary, viewer_role="counselor", privacy_level=1, warning_level=2, is_assigned_counselor=True
    ) == diary
    # 完全授权（2）：责任咨询师可见，管理员默认不可明文查看
    assert DataDesensitizer.mask_diary_text(
        diary, viewer_role="counselor", privacy_level=2, warning_level=0, is_assigned_counselor=True
    ) == diary
    assert "脱敏" in DataDesensitizer.mask_diary_text(
        diary, viewer_role="admin", privacy_level=2, warning_level=3, is_assigned_counselor=False
    )


def test_pbkdf2_password_verify() -> None:
    """验证 PBKDF2-SHA256 哈希生成与比对一致性。"""
    hashed = hash_password_pbkdf2("123456")
    assert verify_password("123456", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    # 与 docs/database.sql 中 admin 种子哈希对齐交叉验证
    seed_admin_hash = (
        "pbkdf2_sha256$100000$79c0eb80f098eaec73158bf5152aed47$"
        "a18fd6bf1f0719d7109951b091019154624ae7074ff512a299ef028ec134efdf"
    )
    assert verify_password("123456", seed_admin_hash) is True
