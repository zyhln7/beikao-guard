"""
操作审计日志写入服务。

所有高敏操作（如登录、修改隐私授权级别、咨询师查阅预警个案详情、
规则变更等）均需记录只追加审计留痕，且上下文摘要不得保存明文密码或敏感全文。
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import AuditLog, SysUser


async def write_audit_log(
    db: AsyncSession,
    *,
    module_name: str,
    action_type: str,
    request_path: str,
    operator: SysUser | None = None,
    target_table: str | None = None,
    target_id: str | None = None,
    client_ip: str | None = None,
    detail: dict[str, Any] | None = None,
    is_high_risk: bool = False,
) -> None:
    """向 `audit_log` 表写入一条不可篡改的操作审计记录。"""
    log = AuditLog(
        operator_id=operator.id if operator else None,
        operator_username=operator.username if operator else "anonymous",
        operator_role=operator.role_code if operator else "anonymous",
        module_name=module_name,
        action_type=action_type,
        target_table=target_table,
        target_id=target_id,
        request_path=request_path,
        client_ip=client_ip or "127.0.0.1",
        detail_json=detail or {},
        is_high_risk=1 if is_high_risk else 0,
    )
    db.add(log)
    await db.commit()
