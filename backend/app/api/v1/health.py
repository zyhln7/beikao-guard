"""健康检查与系统运行状态接口。"""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.redis_client import cache_manager
from app.core.response import ok
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["系统健康检查"])
settings = get_settings()


@router.get("", summary="检查服务、数据库与缓存连通状态")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    """返回后端服务健康状态，便于前端联调与部署探活。"""
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    return ok(
        data={
            "service": settings.app_name,
            "env": settings.app_env,
            "db_mode": settings.effective_db_mode,
            "database": db_status,
            "cache_mode": cache_manager.backend_mode,
        },
        message="服务运行正常" if db_status == "ok" else "服务已启动，但数据库暂未连接",
    )
