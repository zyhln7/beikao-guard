"""
面向考公考研群体的压力画像与心理预警系统 - FastAPI 应用入口。

同时支持：
1. 开发模式：前后端分离运行（Vite 代理 `/api` -> `http://127.0.0.1:8000`）；
2. 绿色免安装打包模式：自动初始化内置 SQLite + 静态托管 Vue 构建产物 `dist/` 与 SPA 路由回退。
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.redis_client import cache_manager
from app.core.response import ok
from app.core.runtime_paths import get_frontend_dist_dir
from app.db.bootstrap import init_sqlite_if_needed
from app.db.session import engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """应用生命周期钩子：初始化 SQLite（若启用）与缓存，关闭时释放连接池。"""
    await init_sqlite_if_needed()
    await cache_manager.init()
    yield
    await cache_manager.close()
    await engine.dispose()


def create_app() -> FastAPI:
    """工厂函数：创建并装配 FastAPI 实例（含可选前端静态资源托管）。"""
    application = FastAPI(
        title=settings.app_name,
        description=(
            "面向考公、考研备考群体的多维压力画像与动态分级心理预警系统后端 API。\n\n"
            "**重要声明**：本系统测评评分、画像标签与预警等级仅用于备考阶段心理状态自我觉察与支持性疏导，"
            "不能替代正规医疗机构的精神心理诊断。"
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # 配置前端跨域白名单
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册全局统一异常处理器
    register_exception_handlers(application)

    # 挂载 v1 业务路由
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    dist_dir = get_frontend_dist_dir()
    index_file = dist_dir / "index.html"
    assets_dir = dist_dir / "assets"

    if index_file.is_file():
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @application.get("/", include_in_schema=False)
        async def serve_spa_root():
            """根路径直接返回前端 SPA 入口页面。"""
            return FileResponse(str(index_file))

        @application.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa_fallback(full_path: str):
            """SPA History 路由回退（API 路径缺失仍精确返回 404）。"""
            if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
                raise HTTPException(status_code=404, detail="请求的接口路径不存在")
            candidate = (dist_dir / full_path).resolve()
            if candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
                return FileResponse(str(candidate))
            return FileResponse(str(index_file))
    else:

        @application.get("/", tags=["根路径"])
        async def root() -> dict:
            """未检测到前端构建产物时的默认欢迎响应。"""
            return ok(
                data={
                    "name": settings.app_name,
                    "docs_url": "/docs",
                    "api_prefix": settings.api_v1_prefix,
                    "db_mode": settings.effective_db_mode,
                },
                message="后端服务已就绪，请访问 /docs 查看在线接口文档",
            )

    return application


app = create_app()
