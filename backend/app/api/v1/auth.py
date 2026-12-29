"""
认证与隐私授权接口模块（登录、考生注册、登出、个人信息、隐私级别更新）。
"""

import time
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_token_payload, get_current_user
from app.core.desensitize import (
    EXAM_TYPE_LABELS,
    PREP_STAGE_LABELS,
    PRIVACY_LEVEL_LABELS,
    DataDesensitizer,
)
from app.core.exceptions import BusinessException
from app.core.redis_client import cache_manager
from app.core.response import ok
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.entities import SysRole, SysUser, SysUserRole
from app.schemas.auth import (
    LoginRequest,
    PrivacyUpdateRequest,
    ProfileUpdateRequest,
    StudentRegisterRequest,
    TokenResponse,
    UserProfileVO,
)
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/auth", tags=["登录认证与隐私授权"])

ROLE_LABELS: dict[str, str] = {
    "student": "考生用户",
    "counselor": "心理咨询师",
    "admin": "系统管理员",
}


def build_user_profile_vo(user: SysUser) -> UserProfileVO:
    """将数据库用户实体转换为统一脱敏视图对象。"""
    return UserProfileVO(
        id=user.id,
        username=user.username,
        real_name_masked=DataDesensitizer.mask_real_name(user.real_name),
        nickname=user.nickname or DataDesensitizer.mask_real_name(user.real_name),
        phone_masked=DataDesensitizer.mask_phone(user.phone),
        email_masked=DataDesensitizer.mask_email(user.email),
        role_code=user.role_code,
        role_label=ROLE_LABELS.get(user.role_code, "未知角色"),
        exam_type=user.exam_type,
        exam_type_label=EXAM_TYPE_LABELS.get(user.exam_type or "", None),
        prep_stage=user.prep_stage,
        prep_stage_label=PREP_STAGE_LABELS.get(user.prep_stage or "", None),
        target_exam_date=user.target_exam_date,
        privacy_level=user.privacy_level,
        privacy_level_label=PRIVACY_LEVEL_LABELS.get(user.privacy_level, "未知策略"),
        emergency_contact_name_masked=DataDesensitizer.mask_real_name(user.emergency_contact_name)
        if user.emergency_contact_name
        else None,
        emergency_contact_phone_masked=DataDesensitizer.mask_phone(user.emergency_contact_phone)
        if user.emergency_contact_phone
        else None,
        title_specialty=user.title_specialty,
    )


@router.post("/login", summary="三端统一账号登录")
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """校验账号密码并签发 JWT 访问令牌，同时写入登录审计日志。"""
    stmt = select(SysUser).where(
        SysUser.username == body.username.strip(),
        SysUser.is_deleted == 0,
    )
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise BusinessException("账号或密码不正确，请核对后重试", code=401)
    if user.status != 1:
        raise BusinessException("该账号已被停用，请联系系统管理员", code=403)

    user.last_login_at = datetime.now()
    await db.commit()
    await db.refresh(user)

    token, expires_in = create_access_token(
        user_id=user.id,
        username=user.username,
        role_code=user.role_code,
    )

    await write_audit_log(
        db,
        module_name="登录认证",
        action_type="login",
        request_path=request.url.path,
        operator=user,
        target_table="sys_user",
        target_id=str(user.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"role_code": user.role_code},
        is_high_risk=False,
    )

    result = TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=build_user_profile_vo(user),
    )
    return ok(data=result.model_dump(mode="json"), message="登录成功，欢迎回来")


@router.post("/register", summary="考生账号自主注册")
async def register_student(
    body: StudentRegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """注册新的考生账号（强制绑定 student 角色，防止越权注册管理/咨询账号）。"""
    username = body.username.strip()
    exists = (
        await db.execute(select(SysUser.id).where(SysUser.username == username))
    ).scalar_one_or_none()
    if exists is not None:
        raise BusinessException("该登录账号已被使用，请更换其他账号", code=409)

    user = SysUser(
        username=username,
        password_hash=hash_password(body.password),
        real_name=body.real_name.strip(),
        nickname=(body.nickname or body.real_name[:1] + "同学").strip(),
        phone=body.phone.strip() if body.phone else None,
        role_code="student",
        exam_type=body.exam_type,
        prep_stage=body.prep_stage,
        target_exam_date=body.target_exam_date,
        privacy_level=body.privacy_level,
        status=1,
    )
    db.add(user)
    await db.flush()

    # 同步维护 RBAC 用户角色关联表（使用 ORM 实体以 100% 兼容 MySQL 与 SQLite）
    role_id = (
        await db.execute(select(SysRole.id).where(SysRole.role_code == "student").limit(1))
    ).scalar_one_or_none()
    if role_id is not None:
        db.add(SysUserRole(user_id=user.id, role_id=role_id))
    await db.commit()
    await db.refresh(user)

    await write_audit_log(
        db,
        module_name="登录认证",
        action_type="register_student",
        request_path=request.url.path,
        operator=user,
        target_table="sys_user",
        target_id=str(user.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"exam_type": body.exam_type, "prep_stage": body.prep_stage},
        is_high_risk=False,
    )

    return ok(data=build_user_profile_vo(user).model_dump(mode="json"), message="注册成功，请登录使用")


@router.post("/logout", summary="退出登录并注销当前令牌")
async def logout(
    payload: dict = Depends(get_current_token_payload),
) -> dict:
    """将当前 JWT 令牌 JTI 写入黑名单（Redis 或进程内存缓存）。"""
    jti = str(payload.get("jti", ""))
    exp = int(payload.get("exp", 0))
    ttl = max(exp - int(time.time()), 60)
    await cache_manager.blacklist_token(jti, ttl_seconds=ttl)
    return ok(message="已安全退出登录")


@router.get("/me", summary="获取当前登录用户脱敏信息")
async def get_me(current_user: SysUser = Depends(get_current_user)) -> dict:
    """返回当前登录账号的脱敏基础资料与隐私授权配置。"""
    return ok(
        data=build_user_profile_vo(current_user).model_dump(mode="json"),
        message="获取个人信息成功",
    )


@router.put("/privacy", summary="考生更新个人隐私授权可见级别")
async def update_privacy(
    body: PrivacyUpdateRequest,
    request: Request,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新当前考生的隐私授权级别并记录高敏操作审计日志。"""
    if current_user.role_code != "student":
        raise BusinessException("仅考生用户可设置个人数据隐私授权策略", code=403)

    old_level = current_user.privacy_level
    current_user.privacy_level = body.privacy_level
    await db.commit()
    await db.refresh(current_user)

    await write_audit_log(
        db,
        module_name="隐私授权",
        action_type="update_privacy_level",
        request_path=request.url.path,
        operator=current_user,
        target_table="sys_user",
        target_id=str(current_user.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"before": old_level, "after": body.privacy_level},
        is_high_risk=True,
    )

    return ok(
        data=build_user_profile_vo(current_user).model_dump(mode="json"),
        message="隐私授权策略已更新生效",
    )


@router.put("/profile", summary="更新个人备考档案与考试类型设置")
async def update_profile(
    body: ProfileUpdateRequest,
    request: Request,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """支持用户更新昵称、联系方式；考生可更新考试类型、备考阶段、目标日期与紧急联系人。"""
    changed_fields: list[str] = []

    if body.nickname is not None:
        current_user.nickname = body.nickname.strip() or current_user.nickname
        changed_fields.append("nickname")
    if body.phone is not None:
        current_user.phone = body.phone.strip() or None
        changed_fields.append("phone")

    if current_user.role_code == "student":
        if body.exam_type is not None:
            current_user.exam_type = body.exam_type
            changed_fields.append("exam_type")
        if body.prep_stage is not None:
            current_user.prep_stage = body.prep_stage
            changed_fields.append("prep_stage")
        if body.target_exam_date is not None:
            current_user.target_exam_date = body.target_exam_date
            changed_fields.append("target_exam_date")
        if body.emergency_contact_name is not None:
            current_user.emergency_contact_name = body.emergency_contact_name.strip() or None
            changed_fields.append("emergency_contact_name")
        if body.emergency_contact_phone is not None:
            current_user.emergency_contact_phone = body.emergency_contact_phone.strip() or None
            changed_fields.append("emergency_contact_phone")

    await db.commit()
    await db.refresh(current_user)

    await write_audit_log(
        db,
        module_name="个人档案",
        action_type="update_profile",
        request_path=request.url.path,
        operator=current_user,
        target_table="sys_user",
        target_id=str(current_user.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"changed_fields": changed_fields},
        is_high_risk=False,
    )

    return ok(
        data=build_user_profile_vo(current_user).model_dump(mode="json"),
        message="个人备考档案已保存",
    )
