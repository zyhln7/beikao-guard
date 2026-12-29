"""
安全认证工具模块（密码加盐哈希校验与 JWT 令牌签发/解析）。

密码存储兼容两种强哈希格式：
1. `bcrypt`（`$2a$` / `$2b$` / `$2y$`）—— 新注册与修改密码默认采用；
2. `pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>` —— 供跨平台种子数据脚本精确初始化使用。
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.exceptions import BusinessException

settings = get_settings()

PBKDF2_ITERATIONS = 100_000


def hash_password(plain_password: str) -> str:
    """使用 bcrypt 对明文密码进行单向加盐哈希。"""
    if not plain_password:
        raise BusinessException("密码不能为空", code=400)
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def hash_password_pbkdf2(plain_password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    """使用标准库 PBKDF2-SHA256 生成单向加盐哈希（便于无第三方依赖脚本验证）。"""
    salt_hex = secrets.token_hex(16)
    digest_hex = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        iterations,
        dklen=32,
    ).hex()
    return f"pbkdf2_sha256${iterations}${salt_hex}${digest_hex}"


def verify_password(plain_password: str, password_hash: str) -> bool:
    """校验明文密码与数据库保存的加盐哈希是否匹配（采用恒定时间比对防时序攻击）。"""
    if not plain_password or not password_hash:
        return False

    if password_hash.startswith("pbkdf2_sha256$"):
        parts = password_hash.split("$")
        if len(parts) != 4:
            return False
        try:
            iterations = int(parts[1])
            salt_bytes = bytes.fromhex(parts[2])
            expected_hex = parts[3]
        except ValueError:
            return False
        computed_hex = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt_bytes,
            iterations,
            dklen=len(expected_hex) // 2,
        ).hex()
        return hmac.compare_digest(computed_hex, expected_hex)

    if password_hash.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
        except ValueError:
            return False

    return False


def create_access_token(
    user_id: int,
    username: str,
    role_code: str,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    """
    签发 JWT 访问令牌。

    返回值：(token 字符串, 过期秒数)。
    """
    expire_mins = expires_minutes or settings.jwt_expire_minutes
    now = datetime.now(timezone.utc)
    expire_at = now + timedelta(minutes=expire_mins)
    jti = secrets.token_hex(16)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "username": username,
        "role": role_code,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expire_mins * 60


def decode_access_token(token: str) -> dict[str, Any]:
    """解析并校验 JWT 令牌，过期或签名异常时抛出中文 401 业务异常。"""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise BusinessException("登录状态已过期，请重新登录", code=401) from exc
    except jwt.InvalidTokenError as exc:
        raise BusinessException("无效的认证令牌，请重新登录", code=401) from exc
