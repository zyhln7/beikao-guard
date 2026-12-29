"""
从本地 MySQL `exam_stress_guard` 数据库导出全部 24 张表的种子数据至 `app/data/seed_data.json`。

用于绿色免安装打包版的内置 SQLite 零配置自动初始化，确保演示数据与 MySQL 100% 一致。
"""

import json
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pymysql
from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

# 严格按外键依赖顺序排列的全部 24 张表
ORDERED_TABLES = [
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


def json_default(obj):
    if isinstance(obj, datetime):
        return obj.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(obj, date):
        return obj.strftime("%Y-%m-%d")
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)


def main() -> None:
    env = dotenv_values(BACKEND_DIR / ".env")
    conn = pymysql.connect(
        host=env.get("DB_HOST", "127.0.0.1"),
        port=int(env.get("DB_PORT", 3306)),
        user=env.get("DB_USER", "root"),
        password=env.get("DB_PASSWORD", ""),
        database=env.get("DB_NAME", "exam_stress_guard"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    export_data: dict[str, list[dict]] = {}
    total_rows = 0
    try:
        with conn.cursor() as cur:
            for table in ORDERED_TABLES:
                cur.execute(f"SELECT * FROM `{table}` ORDER BY `id` ASC")
                rows = cur.fetchall()
                # MySQL 返回 JSON 列为字符串，提前反序列化为原生 dict/list 以便 SQLAlchemy 正确写入
                for row in rows:
                    for key, val in list(row.items()):
                        if key.endswith("_json") and isinstance(val, str):
                            try:
                                row[key] = json.loads(val)
                            except ValueError:
                                pass
                export_data[table] = rows
                total_rows += len(rows)
                print(f"  {table}: {len(rows)} 行")
    finally:
        conn.close()

    out_path = BACKEND_DIR / "app" / "data" / "seed_data.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(export_data, ensure_ascii=False, indent=2, default=json_default),
        encoding="utf-8",
    )
    print(f"EXPORT_OK -> {out_path}（共 {len(ORDERED_TABLES)} 张表，{total_rows} 条记录）")


if __name__ == "__main__":
    main()
