"""
FastAPI 通用依赖注入模块（登录鉴权、当前用户解析、RBAC 角色权限守卫）。
"""

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BusinessException
from app.core.redis_client import cache_manager
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.entities import SysUser

# Bearer Token 自动提取器（不自动抛英文 403，统一交由中文业务异常接管）
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """解析并校验请求头中的 Bearer JWT 令牌，并校验黑名单状态。"""
    if credentials is None or not credentials.credentials:
        raise BusinessException("请先登录后再访问该资源", code=401)

    payload = decode_access_token(credentials.credentials)
    jti = str(payload.get("jti", ""))
    if await cache_manager.is_token_blacklisted(jti):
        raise BusinessException("当前登录态已注销，请重新登录", code=401)
    return payload


async def get_current_user(
    payload: dict = Depends(get_current_token_payload),
    db: AsyncSession = Depends(get_db),
) -> SysUser:
    """根据 JWT 中的用户 ID 查询当前有效用户实体。"""
    try:
        user_id = int(payload.get("sub", "0"))
    except ValueError as exc:
        raise BusinessException("无效的用户身份凭证", code=401) from exc

    stmt = select(SysUser).where(SysUser.id == user_id, SysUser.is_deleted == 0)
    user = (await db.execute(stmt)).scalar_one_or_none()
    if user is None:
        raise BusinessException("用户账号不存在或已被注销", code=401)
    if user.status != 1:
        raise BusinessException("该账号已被停用，请联系系统管理员", code=403)
    return user


def require_roles(*allowed_roles: str) -> Callable:
    """生成基于 RBAC 的角色访问守卫依赖。"""

    async def _checker(current_user: SysUser = Depends(get_current_user)) -> SysUser:
        if current_user.role_code not in allowed_roles:
            raise BusinessException("您没有权限访问该功能模块", code=403)
        return current_user

    return _checker
