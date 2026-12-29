"""
免安装 SQLite 数据库自动建表与种子数据初始化模块。

当系统运行于 SQLite 模式且检测到库为空（无用户记录）时：
1. 自动调用 SQLAlchemy `Base.metadata.create_all` 创建全部 24 张业务与权限表；
2. 自动读取内置 `app/data/seed_data.json` 并按外键顺序无损写入演示种子数据；
3. 重启应用后检测到已有数据，跳过初始化，永久保留用户的测评、打卡与管理操作记录。
"""

import json
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Date, DateTime, Numeric, func, insert, select

from app.core.config import get_settings
from app.core.runtime_paths import get_seed_json_path
from app.db.session import AsyncSessionLocal, Base, engine
from app.models import entities  # noqa: F401 - 确保全部 24 个 ORM 模型注册到 metadata
from app.models.entities import SysUser

logger = logging.getLogger(__name__)
settings = get_settings()

ORDERED_TABLES: list[str] = [
    "sys_user",
    "sys_role",
    "sys_permission",
    "sys_user_role",
    "sys_role_permission",
    "scale_info",
    "scale_question",
    "scale_norm_rule",
    "assessment_record",
    "daily_checkin",
    "study_sleep_log",
    "stress_tag",
    "user_stress_profile",
    "warning_rule",
    "warning_ticket",
    "counselor_schedule",
    "appointment_record",
    "intervention_record",
    "crisis_referral",
    "resource_item",
    "resource_practice_log",
    "notification_message",
    "audit_log",
    "scoring_model_config",
]


def _coerce_value(column, value: Any) -> Any:
    """将 JSON 导出的字符串/数字精准还原为 SQLAlchemy 列类型。"""
    if value is None:
        return None
    col_type = column.type
    if isinstance(col_type, DateTime) and isinstance(value, str):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(value[:19], fmt)
            except ValueError:
                continue
        return datetime.fromisoformat(value)
    if isinstance(col_type, Date) and not isinstance(col_type, DateTime) and isinstance(value, str):
        return date.fromisoformat(value[:10])
    if isinstance(col_type, Numeric) and not isinstance(value, Decimal):
        return Decimal(str(value))
    return value


async def init_sqlite_if_needed() -> None:
    """仅在 SQLite 模式下自动建表并在空库时灌入全部演示种子数据。"""
    if not settings.is_sqlite:
        return

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        existing_count = (await session.execute(select(func.count(SysUser.id)))).scalar_one()
        if existing_count > 0:
            logger.info("内置 SQLite 数据库已就绪（现有用户数=%s），跳过种子初始化", existing_count)
            return

        seed_path = get_seed_json_path()
        if not seed_path.exists():
            logger.warning("未找到种子数据文件：%s，仅保留空表结构", seed_path)
            return

        seed_data: dict[str, list[dict[str, Any]]] = json.loads(seed_path.read_text(encoding="utf-8"))
        total_inserted = 0

        for table_name in ORDERED_TABLES:
            rows = seed_data.get(table_name) or []
            if not rows:
                continue
            table_obj = Base.metadata.tables.get(table_name)
            if table_obj is None:
                continue
            cleaned_rows = []
            for raw_row in rows:
                mapped: dict[str, Any] = {}
                for col in table_obj.columns:
                    if col.name in raw_row:
                        mapped[col.name] = _coerce_value(col, raw_row[col.name])
                cleaned_rows.append(mapped)
            await session.execute(insert(table_obj), cleaned_rows)
            total_inserted += len(cleaned_rows)

        await session.commit()
        logger.info("内置 SQLite 首次初始化完成：已建表 24 张，导入演示数据 %s 条", total_inserted)
