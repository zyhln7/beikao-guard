"""
考生端【备考作息与学习数据接入】接口模块。

支持手动录入/编辑每日学习时长、睡眠时长、起卧时间、规律度评分（留空自动估算）与模考成绩波动；
同时支持下载标准 UTF-8-SIG 中文 CSV 模板与批量导入（逐行严格校验并返回具体中文错误明细）。
"""

import csv
import io
import re
from datetime import date

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import StudySleepLog, SysUser
from app.schemas.modules import StudySleepSaveRequest
from app.services.assessment_service import estimate_sleep_regularity, safe_decimal

router = APIRouter(prefix="/student/study-logs", tags=["考生端-备考作息与学习数据接入"])

TIME_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

CSV_HEADERS = [
    "日期(YYYY-MM-DD)*",
    "有效学习时长(小时)*",
    "睡眠时长(小时)*",
    "就寝时间(HH:mm)",
    "起床时间(HH:mm)",
    "作息规律度(0-100)",
    "模考科目",
    "模考得分",
    "模考分数波动",
]


def _serialize_log(item: StudySleepLog) -> dict:
    return {
        "id": item.id,
        "log_date": str(item.log_date),
        "study_hours": float(item.study_hours),
        "sleep_hours": float(item.sleep_hours),
        "bed_time": item.bed_time or "",
        "wake_time": item.wake_time or "",
        "regularity_score": item.regularity_score,
        "mock_subject": item.mock_subject or "",
        "mock_score": float(item.mock_score) if item.mock_score is not None else None,
        "mock_delta": float(item.mock_delta) if item.mock_delta is not None else None,
        "data_source": item.data_source,
        "data_source_label": "批量导入" if item.data_source == "import" else "手动录入",
    }


def decode_csv_bytes(raw_bytes: bytes) -> str:
    """智能解码 CSV 文件字节流（兼容 UTF-8-SIG / UTF-8 / Excel 中文默认 GBK）。"""
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise BusinessException("CSV 文件编码无法识别，请使用 UTF-8 或 GBK 编码保存后重试", code=400)


def parse_study_csv_rows(text: str) -> tuple[list[dict], list[dict]]:
    """
    纯函数解析并逐行校验作息 CSV 内容。

    返回：(合法记录列表, 错误行明细列表)。
    """
    reader = csv.reader(io.StringIO(text.strip()))
    all_rows = list(reader)
    if len(all_rows) < 2:
        raise BusinessException("CSV 文件至少需包含 1 行表头与 1 行有效数据", code=400)

    valid_items: list[dict] = []
    errors: list[dict] = []

    for row_idx, row in enumerate(all_rows[1:], start=2):
        # 跳过纯空行
        if not any(cell.strip() for cell in row):
            continue
        padded = row + [""] * max(0, 9 - len(row))
        date_str, study_str, sleep_str, bed_str, wake_str, reg_str, subj_str, score_str, delta_str = [
            cell.strip() for cell in padded[:9]
        ]

        row_errs: list[str] = []
        parsed_date = None
        study_val = None
        sleep_val = None
        reg_val = None
        score_val = None
        delta_val = None

        try:
            parsed_date = date.fromisoformat(date_str)
        except ValueError:
            row_errs.append("日期格式需为 YYYY-MM-DD")

        try:
            study_val = float(study_str)
            if not (0 <= study_val <= 24):
                row_errs.append("有效学习时长须在 0~24 小时之间")
        except ValueError:
            row_errs.append("有效学习时长为必填数字")

        try:
            sleep_val = float(sleep_str)
            if not (0 <= sleep_val <= 24):
                row_errs.append("睡眠时长须在 0~24 小时之间")
        except ValueError:
            row_errs.append("睡眠时长为必填数字")

        if bed_str and not TIME_HHMM_RE.match(bed_str):
            row_errs.append("就寝时间格式需为 HH:mm")
        if wake_str and not TIME_HHMM_RE.match(wake_str):
            row_errs.append("起床时间格式需为 HH:mm")

        if reg_str:
            try:
                reg_val = int(float(reg_str))
                if not (0 <= reg_val <= 100):
                    row_errs.append("作息规律度须在 0~100 之间")
            except ValueError:
                row_errs.append("作息规律度须为整数")

        if score_str:
            try:
                score_val = float(score_str)
                if not (0 <= score_val <= 500):
                    row_errs.append("模考得分须在 0~500 之间")
            except ValueError:
                row_errs.append("模考得分须为数字")

        if delta_str:
            try:
                delta_val = float(delta_str)
            except ValueError:
                row_errs.append("模考分数波动须为数字")

        if row_errs:
            errors.append({"row": row_idx, "reason": "；".join(row_errs)})
            continue

        valid_items.append(
            {
                "log_date": parsed_date,
                "study_hours": study_val,
                "sleep_hours": sleep_val,
                "bed_time": bed_str or None,
                "wake_time": wake_str or None,
                "regularity_score": reg_val,
                "mock_subject": subj_str or None,
                "mock_score": score_val,
                "mock_delta": delta_val,
            }
        )

    return valid_items, errors


async def _upsert_study_log(
    db: AsyncSession,
    user_id: int,
    payload: dict,
    data_source: str,
) -> StudySleepLog:
    """按 (user_id, log_date) 新增或覆盖更新一条备考作息记录。"""
    reg_score = payload["regularity_score"]
    if reg_score is None:
        reg_score = estimate_sleep_regularity(payload["sleep_hours"], payload["bed_time"])

    # 若录入了模考科目与分数但未填波动值，尝试自动与同科目上次记录做差
    mock_delta = payload["mock_delta"]
    if payload["mock_subject"] and payload["mock_score"] is not None and mock_delta is None:
        prev = (
            await db.execute(
                select(StudySleepLog)
                .where(
                    StudySleepLog.user_id == user_id,
                    StudySleepLog.mock_subject == payload["mock_subject"],
                    StudySleepLog.mock_score.is_not(None),
                    StudySleepLog.log_date < payload["log_date"],
                    StudySleepLog.is_deleted == 0,
                )
                .order_by(desc(StudySleepLog.log_date))
                .limit(1)
            )
        ).scalar_one_or_none()
        if prev and prev.mock_score is not None:
            mock_delta = round(float(payload["mock_score"]) - float(prev.mock_score), 1)

    existing = (
        await db.execute(
            select(StudySleepLog).where(
                StudySleepLog.user_id == user_id,
                StudySleepLog.log_date == payload["log_date"],
            )
        )
    ).scalar_one_or_none()

    if existing:
        existing.study_hours = safe_decimal(payload["study_hours"])
        existing.sleep_hours = safe_decimal(payload["sleep_hours"])
        existing.bed_time = payload["bed_time"]
        existing.wake_time = payload["wake_time"]
        existing.regularity_score = reg_score
        existing.mock_subject = payload["mock_subject"]
        existing.mock_score = safe_decimal(payload["mock_score"])
        existing.mock_delta = safe_decimal(mock_delta)
        existing.data_source = data_source
        existing.is_deleted = 0
        return existing

    record = StudySleepLog(
        user_id=user_id,
        log_date=payload["log_date"],
        study_hours=safe_decimal(payload["study_hours"]),
        sleep_hours=safe_decimal(payload["sleep_hours"]),
        bed_time=payload["bed_time"],
        wake_time=payload["wake_time"],
        regularity_score=reg_score,
        mock_subject=payload["mock_subject"],
        mock_score=safe_decimal(payload["mock_score"]),
        mock_delta=safe_decimal(mock_delta),
        data_source=data_source,
    )
    db.add(record)
    return record


@router.get("", summary="分页查询本人备考作息与模考数据及统计摘要")
async def list_study_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """查询本人记录列表并返回近 14 天趋势与平均值汇总。"""
    base_where = [StudySleepLog.user_id == current_user.id, StudySleepLog.is_deleted == 0]
    total = int((await db.execute(select(func.count(StudySleepLog.id)).where(*base_where))).scalar_one())
    rows = (
        await db.execute(
            select(StudySleepLog)
            .where(*base_where)
            .order_by(desc(StudySleepLog.log_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    recent_14 = list(
        reversed(
            (
                await db.execute(
                    select(StudySleepLog)
                    .where(*base_where)
                    .order_by(desc(StudySleepLog.log_date))
                    .limit(14)
                )
            ).scalars().all()
        )
    )
    avg_study = (
        round(sum(float(i.study_hours) for i in recent_14) / len(recent_14), 1) if recent_14 else 0.0
    )
    avg_sleep = (
        round(sum(float(i.sleep_hours) for i in recent_14) / len(recent_14), 1) if recent_14 else 0.0
    )
    avg_reg = (
        round(sum(i.regularity_score for i in recent_14) / len(recent_14), 1) if recent_14 else 0.0
    )
    latest_mock = next(
        (i for i in reversed(recent_14) if i.mock_score is not None),
        None,
    )

    return ok(
        data={
            "items": [_serialize_log(r) for r in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
            "summary": {
                "avg_study_hours": avg_study,
                "avg_sleep_hours": avg_sleep,
                "avg_regularity": avg_reg,
                "latest_mock": _serialize_log(latest_mock) if latest_mock else None,
            },
            "trend_14d": [
                {
                    "date": str(r.log_date),
                    "study_hours": float(r.study_hours),
                    "sleep_hours": float(r.sleep_hours),
                    "regularity_score": r.regularity_score,
                }
                for r in recent_14
            ],
        },
        message="备考作息与模考数据获取成功",
    )


@router.get("/template", summary="下载标准 CSV 批量导入模板（UTF-8 带 BOM）")
async def download_csv_template() -> Response:
    """生成可直接用 Excel 编辑并保存的简体中文 CSV 示例模板。"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(CSV_HEADERS)
    writer.writerow(["2026-12-20", "8.5", "7.0", "23:30", "06:30", "82", "行测", "71.5", "3.0"])
    writer.writerow(["2026-12-21", "9.5", "6.2", "00:30", "06:42", "", "申论", "64.0", "-2.0"])
    content = output.getvalue().encode("utf-8-sig")
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="study_sleep_template.csv"'},
    )


@router.post("/import-csv", summary="批量上传导入作息与学习 CSV 数据")
async def import_csv_logs(
    file: UploadFile = File(..., description="标准 UTF-8 / GBK CSV 文件"),
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """逐行校验 CSV 内容，合法行按日期新增或更新入库，并返回详细错误行报告。"""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise BusinessException("仅支持上传 .csv 格式文件（Excel 可另存为 CSV）", code=400)

    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise BusinessException("CSV 文件大小不能超过 2 MB", code=400)

    text = decode_csv_bytes(raw)
    valid_items, errors = parse_study_csv_rows(text)

    for payload in valid_items:
        await _upsert_study_log(db, current_user.id, payload, data_source="import")
    await db.commit()

    if valid_items:
        try:
            from app.services.profile_engine import recompute_user_profile

            await recompute_user_profile(
                db, current_user, trigger_source="checkin_window", create_ticket_if_needed=True
            )
        except Exception:
            pass

    return ok(
        data={
            "total_rows": len(valid_items) + len(errors),
            "success_count": len(valid_items),
            "failed_count": len(errors),
            "errors": errors,
        },
        message=f"导入完成：成功 {len(valid_items)} 条，失败 {len(errors)} 条",
    )


@router.post("", summary="手动新增或更新指定日期备考作息与模考数据")
async def save_study_log(
    body: StudySleepSaveRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """手动录入每日有效学习时长、睡眠时长、作息与模考成绩。"""
    record = await _upsert_study_log(db, current_user.id, body.model_dump(), data_source="manual")
    await db.commit()
    await db.refresh(record)

    # 双模式触发：作息/模考录入后自动重算当日五维压力画像快照
    try:
        from app.services.profile_engine import recompute_user_profile

        await recompute_user_profile(
            db, current_user, trigger_source="checkin_window", create_ticket_if_needed=True
        )
    except Exception:
        pass

    return ok(data=_serialize_log(record), message="备考作息与学习数据已保存")


@router.put("/{log_id}", summary="修改本人指定备考作息记录")
async def update_study_log(
    log_id: int,
    body: StudySleepSaveRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新指定 ID 的本人作息记录。"""
    record = (
        await db.execute(
            select(StudySleepLog).where(
                StudySleepLog.id == log_id,
                StudySleepLog.user_id == current_user.id,
                StudySleepLog.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise BusinessException("未找到该作息记录", code=404)

    reg_score = body.regularity_score
    if reg_score is None:
        reg_score = estimate_sleep_regularity(body.sleep_hours, body.bed_time)

    record.study_hours = safe_decimal(body.study_hours)
    record.sleep_hours = safe_decimal(body.sleep_hours)
    record.bed_time = body.bed_time
    record.wake_time = body.wake_time
    record.regularity_score = reg_score
    record.mock_subject = (body.mock_subject or "").strip() or None
    record.mock_score = safe_decimal(body.mock_score)
    record.mock_delta = safe_decimal(body.mock_delta)
    await db.commit()
    await db.refresh(record)
    return ok(data=_serialize_log(record), message="作息记录已更新")


@router.delete("/{log_id}", summary="删除本人指定备考作息记录")
async def delete_study_log(
    log_id: int,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """逻辑删除本人作息与学习记录。"""
    record = (
        await db.execute(
            select(StudySleepLog).where(
                StudySleepLog.id == log_id,
                StudySleepLog.user_id == current_user.id,
                StudySleepLog.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise BusinessException("未找到该作息记录", code=404)

    record.is_deleted = 1
    await db.commit()
    return ok(message="作息记录已删除")
