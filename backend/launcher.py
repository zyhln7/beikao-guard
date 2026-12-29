"""
《面向考公考研群体的压力画像与心理预警系统》绿色免安装启动器入口。

供 PyInstaller 打包为 `心晴备考守护.exe`：
- 自动探测空闲端口（默认首选 18000，被占用自动顺延至 18050）；
- 自动初始化内置 SQLite 数据库并灌入演示数据（无需目标电脑安装 Python/Node/MySQL/Redis）；
- 服务就绪后自动弹出系统默认浏览器打开界面；
- 关闭本窗口或按 Ctrl+C 即可安全退出服务。
"""

import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app.core.config import get_settings
from app.main import app


def find_available_port(preferred: int = 18000, max_tries: int = 50) -> int:
    """从首选端口开始探测本地可用 TCP 端口，避免与常用端口冲突。"""
    for offset in range(max_tries):
        port = preferred + offset
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return preferred


def wait_and_open_browser(port: int) -> None:
    """后台轮询健康检查接口，服务就绪后自动弹出默认浏览器。"""
    url = f"http://127.0.0.1:{port}"
    health_url = f"{url}/api/v1/health"
    ready = False
    for _ in range(60):
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.3)

    if ready and os.environ.get("ESG_NO_BROWSER") != "1":
        webbrowser.open(url)


def print_banner(port: int, db_mode: str, db_path: str) -> None:
    """输出温和清晰的中文运行提示信息。"""
    print("=" * 68)
    print("  面向考公考研群体的压力画像与心理预警系统（绿色免安装版）")
    print("=" * 68)
    print(f"  访问地址：http://127.0.0.1:{port}")
    print(f"  接口文档：http://127.0.0.1:{port}/docs")
    print(f"  数据模式：{db_mode.upper()}" + (f"（本地文件：{db_path}）" if db_mode == "sqlite" else ""))
    print("-" * 68)
    print("  默认演示账号（统一密码：123456）：")
    print("    • 系统管理员：admin")
    print("    • 心理咨询师：counselor（副账号：counselor2）")
    print("    • 考生用户  ：student")
    print("-" * 68)
    print("  使用期间请保持本窗口开启；关闭窗口或按 Ctrl+C 即可退出系统。")
    print("  免责提示：测评结果仅作自我觉察与疏导参考，不能替代医疗诊断。")
    print("  全国统一心理援助热线：12356 ｜ 希望24热线：400-161-9995")
    print("=" * 68)


def main() -> None:
    """启动 FastAPI 服务并自动唤起浏览器。"""
    try:
        settings = get_settings()
        port_env = os.environ.get("ESG_PORT", "").strip()
        port = int(port_env) if port_env.isdigit() else find_available_port(18000)

        print_banner(port, settings.effective_db_mode, settings.resolved_sqlite_path)

        browser_thread = threading.Thread(
            target=wait_and_open_browser,
            args=(port,),
            daemon=True,
        )
        browser_thread.start()

        # 关闭 uvicorn 默认 color/isatty formatter，防止打包控制台异常
        config = uvicorn.Config(
            app=app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            log_config=None,
            access_log=False,
        )
        server = uvicorn.Server(config)
        server.run()
    except KeyboardInterrupt:
        print("\n系统已安全退出，感谢使用。")
    except Exception as exc:
        print(f"\n[启动失败] {exc}")
        if os.environ.get("ESG_NO_BROWSER") != "1":
            try:
                input("按回车键退出...")
            except EOFError:
                pass
        sys.exit(1)


if __name__ == "__main__":
    main()
