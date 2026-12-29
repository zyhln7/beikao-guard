"""
PyInstaller 打包态与开发态运行时路径统一解析模块。

- 只读内置资源目录（`frontend/dist`、`seed_data.json`）：
  打包态下位于 `sys._MEIPASS`（PyInstaller 6.x `_internal` 目录），开发态下位于工程源码目录。
- 可读写数据目录（SQLite 数据库文件、可选外部 `.env` 覆盖配置）：
  打包态下位于可执行文件同级 `data/` 目录（关闭重启数据永久保留），开发态下位于 `backend/data/`。
"""

import sys
from pathlib import Path


def is_frozen() -> bool:
    """判断当前是否运行于 PyInstaller 打包后的可执行环境中。"""
    return bool(getattr(sys, "frozen", False))


def get_app_base_dir() -> Path:
    """获取可读写应用根目录（打包态为 exe 所在目录，开发态为 backend/ 目录）。"""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def get_bundle_resource_dir() -> Path:
    """获取只读内置资源目录（打包态为 sys._MEIPASS，开发态为项目根目录）。"""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def get_data_dir() -> Path:
    """获取并自动创建持久化数据目录（存放 SQLite 数据库文件）。"""
    data_dir = get_app_base_dir() / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_default_sqlite_path() -> Path:
    """返回默认内置 SQLite 数据库文件路径。"""
    return get_data_dir() / "exam_stress_guard.db"


def get_frontend_dist_dir() -> Path:
    """返回前端 Vue 构建产物 `dist/` 目录路径。"""
    bundle_dir = get_bundle_resource_dir()
    candidate = bundle_dir / "frontend_dist"
    if candidate.is_dir():
        return candidate
    return bundle_dir / "frontend" / "dist"


def get_seed_json_path() -> Path:
    """返回内置种子数据 `seed_data.json` 文件路径。"""
    bundle_dir = get_bundle_resource_dir()
    if is_frozen():
        return bundle_dir / "app" / "data" / "seed_data.json"
    return Path(__file__).resolve().parents[1] / "data" / "seed_data.json"


def get_env_file_path() -> Path:
    """返回优先读取的外部 `.env` 配置文件路径。"""
    return get_app_base_dir() / ".env"
