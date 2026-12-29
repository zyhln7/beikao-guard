"""
管理端收官治理模块接口：
1. 群体心理态势看板（6 合 1 聚合统计大屏，不含个体敏感明文）；
2. 隐私分级与 RBAC 权限矩阵管控；
3. 数据脱敏在线测试台与高敏操作审计日志检索；
4. 多维统计分析报表与 Excel 兼容 CSV（UTF-8-SIG）脱敏导出。
"""

import csv
import io
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.desensitize import (
    EXAM_TYPE_LABELS,
    PREP_STAGE_LABELS,
    PRIVACY_LEVEL_LABELS,
    TICKET_STATUS_LABELS,
    WARNING_LEVEL_LABELS,
    DataDesensitizer,
)
from app.core.exceptions import BusinessException
from app.core.response import ok, ok_page
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    SysPermission,
    SysRole,
    SysRolePermission,
    SysUser,
    UserStressProfile,
    WarningTicket,
)
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/admin", tags=["管理端-态势大屏、RBAC权限、脱敏审计与报表导出"])


class RolePermissionsUpdateRequest(BaseModel):
    """更新角色权限集合请求体。"""

    permission_ids: list[int] = Field(default_factory=list, description="目标权限点ID列表")


class DesensitizePreviewRequest(BaseModel):
    """在线脱敏测试台请求体。"""

    real_name: str = Field(default="欧阳雪", max_length=64)
    phone: str = Field(default="13800138001", max_length=32)
    email: str = Field(default="zmy@example.edu.cn", max_length=128)
    emergency_name: str = Field(default="欧阳军", max_length=64)
    emergency_phone: str = Field(default="13700137007", max_length=32)
    diary_text: str = Field(default="昨晚失眠到三点，感觉模考压力特别大。", max_length=500)
    viewer_role: str = Field(default="counselor")
    privacy_level: int = Field(default=1, ge=0, le=2)
    warning_level: int = Field(default=1, ge=0, le=3)
    is_assigned_counselor: bool = Field(default=True)


# ------------------------------------------------------------------
# 一、6 合 1 群体心理态势看板（严格仅输出聚合统计）
# ------------------------------------------------------------------

@router.get("/dashboard/full", summary="群体心理态势聚合看板全量指标")
async def full_dashboard(
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    students = (
        await db.execute(
            select(SysUser).where(SysUser.role_code == "student", SysUser.is_deleted == 0)
        )
    ).scalars().all()
    student_map = {s.id: s for s in students}
    total_students = len(students)
    civil_count = sum(1 for s in students if s.exam_type == "civil_service")
    post_count = sum(1 for s in students if s.exam_type == "postgraduate")

    # 取每位考生最新画像快照
    subq = (
        select(
            UserStressProfile.user_id,
            func.max(UserStressProfile.snapshot_date).label("max_date"),
        )
        .where(UserStressProfile.is_deleted == 0)
        .group_by(UserStressProfile.user_id)
        .subquery()
    )
    latest_profiles = (
        await db.execute(
            select(UserStressProfile).join(
                subq,
                (UserStressProfile.user_id == subq.c.user_id)
                & (UserStressProfile.snapshot_date == subq.c.max_date),
            )
        )
    ).scalars().all()

    level_counts = {0: 0, 1: 0, 2: 0, 3: 0}
    tag_counter: Counter[str] = Counter()
    all_overall: list[float] = []
    exam_dim_buckets: dict[str, dict[str, list[float]]] = {
        "civil_service": {"load": [], "time": [], "efficacy": [], "soma": [], "support": [], "overall": []},
        "postgraduate": {"load": [], "time": [], "efficacy": [], "soma": [], "support": [], "overall": []},
    }

    for p in latest_profiles:
        level_counts[p.warning_level] = level_counts.get(p.warning_level, 0) + 1
        all_overall.append(float(p.overall_score))
        for t in p.matched_tags_json or []:
            tag_counter[str(t)] += 1
        stu = student_map.get(p.user_id)
        if stu and stu.exam_type in exam_dim_buckets:
            b = exam_dim_buckets[stu.exam_type]
            b["load"].append(float(p.dim_academic_load))
            b["time"].append(float(p.dim_time_anxiety))
            b["efficacy"].append(float(p.dim_self_efficacy))
            b["soma"].append(float(p.dim_somatic_symptom))
            b["support"].append(float(p.dim_social_support))
            b["overall"].append(float(p.overall_score))

    def _avg(lst: list[float]) -> float:
        return round(sum(lst) / len(lst), 1) if lst else 0.0

    # 工单统计与近 14 天趋势
    tickets = (
        await db.execute(select(WarningTicket).where(WarningTicket.is_deleted == 0))
    ).scalars().all()
    total_tickets = len(tickets)
    closed_tickets = sum(1 for t in tickets if t.status in (4, 5, 6))
    high_risk_open = sum(1 for t in tickets if t.warning_level == 3 and t.status < 5)
    handle_rate = round((closed_tickets / total_tickets) * 100, 1) if total_tickets else 0.0

    today = date.today()
    dates_14 = [today - timedelta(days=i) for i in range(13, -1, -1)]
    date_strs = [str(d) for d in dates_14]

    recent_profiles = (
        await db.execute(
            select(UserStressProfile).where(
                UserStressProfile.is_deleted == 0,
                UserStressProfile.snapshot_date >= dates_14[0],
            )
        )
    ).scalars().all()
    prof_by_day: dict[str, list[float]] = {}
    for p in recent_profiles:
        prof_by_day.setdefault(str(p.snapshot_date), []).append(float(p.overall_score))

    ticket_by_day: Counter[str] = Counter()
    for t in tickets:
        if t.created_at and t.created_at.date() >= dates_14[0]:
            ticket_by_day[str(t.created_at.date())] += 1

    trend_14d = [
        {
            "date": d_str,
            "avg_overall": _avg(prof_by_day.get(d_str, [])),
            "new_tickets": ticket_by_day.get(d_str, 0),
        }
        for d_str in date_strs
    ]

    return ok(
        data={
            "kpi": {
                "total_students": total_students,
                "civil_count": civil_count,
                "post_count": post_count,
                "avg_overall_score": _avg(all_overall),
                "total_tickets": total_tickets,
                "handle_rate": handle_rate,
                "high_risk_open": high_risk_open,
            },
            "warning_distribution": [
                {"level": lvl, "name": WARNING_LEVEL_LABELS[lvl], "value": level_counts[lvl]}
                for lvl in (0, 1, 2, 3)
            ],
            "exam_radar": {
                "indicators": ["学业负荷", "时间焦虑", "自我效能", "躯体症状", "社会支持"],
                "civil_service": [
                    _avg(exam_dim_buckets["civil_service"][k])
                    for k in ("load", "time", "efficacy", "soma", "support")
                ],
                "postgraduate": [
                    _avg(exam_dim_buckets["postgraduate"][k])
                    for k in ("load", "time", "efficacy", "soma", "support")
                ],
                "civil_avg": _avg(exam_dim_buckets["civil_service"]["overall"]),
                "post_avg": _avg(exam_dim_buckets["postgraduate"]["overall"]),
            },
            "top_tags": [
                {"name": name, "count": cnt} for name, cnt in tag_counter.most_common(10)
            ],
            "trend_14d": trend_14d,
            "privacy_notice": "态势看板严格仅输出脱敏聚合统计，绝不包含任何个体姓名、联系方式、日记原文或量表作答明细。",
        }
    )


# ------------------------------------------------------------------
# 二、隐私分级与 RBAC 权限管控
# ------------------------------------------------------------------

@router.get("/rbac/matrix", summary="获取角色权限点矩阵与考生隐私授权分布")
async def get_rbac_matrix(
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    roles = (
        await db.execute(select(SysRole).where(SysRole.is_deleted == 0).order_by(asc(SysRole.id)))
    ).scalars().all()
    perms = (
        await db.execute(
            select(SysPermission).where(SysPermission.is_deleted == 0).order_by(asc(SysPermission.id))
        )
    ).scalars().all()
    mappings = (
        await db.execute(select(SysRolePermission).where(SysRolePermission.is_deleted == 0))
    ).scalars().all()

    role_perm_map: dict[int, list[int]] = {r.id: [] for r in roles}
    for m in mappings:
        role_perm_map.setdefault(m.role_id, []).append(m.permission_id)

    # 统计考生隐私授权分布（仅人数，不含个人明细）
    students = (
        await db.execute(
            select(SysUser.privacy_level).where(
                SysUser.role_code == "student", SysUser.is_deleted == 0
            )
        )
    ).scalars().all()
    priv_counter = Counter(students)

    return ok(
        data={
            "roles": [
                {
                    "id": r.id,
                    "role_code": r.role_code,
                    "role_name": r.role_name,
                    "description": r.description or "",
                    "permission_ids": role_perm_map.get(r.id, []),
                }
                for r in roles
            ],
            "permissions": [
                {
                    "id": p.id,
                    "perm_code": p.perm_code,
                    "perm_name": p.perm_name,
                    "module_name": p.module_name,
                    "perm_type": p.perm_type,
                    "route_path": p.route_path or "",
                }
                for p in perms
            ],
            "privacy_distribution": [
                {"level": lvl, "label": PRIVACY_LEVEL_LABELS[lvl], "count": priv_counter.get(lvl, 0)}
                for lvl in (0, 1, 2)
            ],
        }
    )


@router.put("/rbac/roles/{role_id}/permissions", summary="更新指定角色的 RBAC 权限点分配")
async def update_role_permissions(
    role_id: int,
    body: RolePermissionsUpdateRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    role = (
        await db.execute(select(SysRole).where(SysRole.id == role_id, SysRole.is_deleted == 0))
    ).scalar_one_or_none()
    if role is None:
        raise BusinessException("未找到指定角色", code=404)

    target_ids = set(body.permission_ids)
    # 防止管理员误撤回自身核心看板权限导致锁死
    if role.role_code == "admin":
        core_perm = (
            await db.execute(
                select(SysPermission.id).where(SysPermission.perm_code == "admin:dashboard:view")
            )
        ).scalar_one_or_none()
        if core_perm is not None and core_perm not in target_ids:
            raise BusinessException("禁止移除系统管理员的核心看板权限，防止管理端锁死", code=400)

    existing_rows = (
        await db.execute(select(SysRolePermission).where(SysRolePermission.role_id == role_id))
    ).scalars().all()
    existing_map = {r.permission_id: r for r in existing_rows}

    for pid, rel in existing_map.items():
        rel.is_deleted = 0 if pid in target_ids else 1
    for pid in target_ids:
        if pid not in existing_map:
            db.add(SysRolePermission(role_id=role_id, permission_id=pid, is_deleted=0))

    await db.commit()

    await write_audit_log(
        db,
        module_name="权限管控",
        action_type="update_role_permissions",
        request_path=request.url.path,
        operator=current_user,
        target_table="sys_role_permission",
        target_id=str(role_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"role_code": role.role_code, "permission_count": len(target_ids)},
        is_high_risk=True,
    )
    return ok(message=f"角色「{role.role_name}」的权限配置已更新生效")


# ------------------------------------------------------------------
# 三、数据脱敏测试台与高敏操作审计日志
# ------------------------------------------------------------------

@router.get("/audit-logs", summary="分页检索系统高敏操作审计日志")
async def list_audit_logs(
    module_name: str | None = Query(default=None),
    operator_username: str | None = Query(default=None),
    is_high_risk: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=50),
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    conditions = [AuditLog.is_deleted == 0]
    if module_name and module_name.strip():
        conditions.append(AuditLog.module_name == module_name.strip())
    if operator_username and operator_username.strip():
        conditions.append(AuditLog.operator_username.like(f"%{operator_username.strip()}%"))
    if is_high_risk in (0, 1):
        conditions.append(AuditLog.is_high_risk == is_high_risk)

    total = int((await db.execute(select(func.count(AuditLog.id)).where(*conditions))).scalar_one())
    rows = (
        await db.execute(
            select(AuditLog)
            .where(*conditions)
            .order_by(desc(AuditLog.created_at), desc(AuditLog.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return ok_page(
        items=[
            {
                "id": r.id,
                "operator_username": r.operator_username or "",
                "operator_role": r.operator_role or "",
                "module_name": r.module_name,
                "action_type": r.action_type,
                "target_table": r.target_table or "",
                "target_id": r.target_id or "",
                "request_path": r.request_path or "",
                "client_ip": r.client_ip or "",
                "detail_json": r.detail_json or {},
                "is_high_risk": bool(r.is_high_risk),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/desensitize/preview", summary="全面字段脱敏规则在线测试沙盒")
async def preview_desensitize(
    body: DesensitizePreviewRequest,
    _: SysUser = Depends(require_roles("admin")),
) -> dict:
    diary_result = DataDesensitizer.mask_diary_text(
        text=body.diary_text,
        viewer_role=body.viewer_role,
        privacy_level=body.privacy_level,
        warning_level=body.warning_level,
        is_owner=(body.viewer_role == "student"),
        is_assigned_counselor=body.is_assigned_counselor,
    )
    answers_result = DataDesensitizer.mask_assessment_answers(
        answers={"1": 3, "2": 2, "9": 1},
        viewer_role=body.viewer_role,
        privacy_level=body.privacy_level,
        warning_level=body.warning_level,
        is_owner=(body.viewer_role == "student"),
        is_assigned_counselor=body.is_assigned_counselor,
    )
    return ok(
        data={
            "fields": [
                {"field": "真实姓名", "raw": body.real_name, "masked": DataDesensitizer.mask_real_name(body.real_name), "rule": "保留姓氏（含常见复姓）"},
                {"field": "手机号码", "raw": body.phone, "masked": DataDesensitizer.mask_phone(body.phone), "rule": "保留前 3 后 4"},
                {"field": "电子邮箱", "raw": body.email, "masked": DataDesensitizer.mask_email(body.email), "rule": "保留首字符与域名"},
                {"field": "紧急联系人", "raw": f"{body.emergency_name} / {body.emergency_phone}", "masked": f"{DataDesensitizer.mask_real_name(body.emergency_name)} / {DataDesensitizer.mask_phone(body.emergency_phone)}", "rule": "姓名与手机号联动掩码"},
                {"field": "心情日记正文", "raw": body.diary_text, "masked": diary_result, "rule": "按隐私授权级别 0/1/2 + 角色 + 预警等级动态过滤"},
                {"field": "量表作答明细", "raw": "{\"1\":3,\"2\":2,\"9\":1}", "masked": str(answers_result), "rule": "按隐私授权级别动态过滤"},
            ]
        }
    )


# ------------------------------------------------------------------
# 四、报表统计与总结导出（Excel 兼容 CSV + 打印版 PDF）
# ------------------------------------------------------------------

async def _build_report_data(
    db: AsyncSession,
    *,
    start_date: date | None,
    end_date: date | None,
    exam_type: str | None,
    warning_level: int | None,
) -> dict[str, Any]:
    stu_stmt = select(SysUser).where(SysUser.role_code == "student", SysUser.is_deleted == 0)
    if exam_type in ("civil_service", "postgraduate"):
        stu_stmt = stu_stmt.where(SysUser.exam_type == exam_type)
    students = (await db.execute(stu_stmt)).scalars().all()
    stu_map = {s.id: s for s in students}
    stu_ids = set(stu_map.keys())

    # 筛选工单
    t_stmt = select(WarningTicket).where(WarningTicket.is_deleted == 0)
    if start_date:
        t_stmt = t_stmt.where(WarningTicket.created_at >= datetime.combine(start_date, datetime.min.time()))
    if end_date:
        t_stmt = t_stmt.where(WarningTicket.created_at <= datetime.combine(end_date, datetime.max.time()))
    if warning_level in (0, 1, 2, 3):
        t_stmt = t_stmt.where(WarningTicket.warning_level == warning_level)
    all_tickets = (await db.execute(t_stmt.order_by(desc(WarningTicket.created_at)))).scalars().all()
    tickets = [t for t in all_tickets if t.student_id in stu_ids]

    level_counter = Counter(t.warning_level for t in tickets)
    status_counter = Counter(t.status for t in tickets)
    cross_counter: Counter[tuple[str, str]] = Counter()
    for s in students:
        cross_counter[(s.exam_type or "unknown", s.prep_stage or "unknown")] += 1

    total_tickets = len(tickets)
    closed_cnt = sum(1 for t in tickets if t.status in (4, 5, 6))
    close_rate = round((closed_cnt / total_tickets) * 100, 1) if total_tickets else 0.0

    summary_text = (
        f"本统计周期覆盖在册备考考生 {len(students)} 人，累计产生心理预警工单 {total_tickets} 件，"
        f"其中已降级/结案/转介闭环 {closed_cnt} 件（闭环处置率 {close_rate}%）；"
        f"高危红色工单 {level_counter.get(3, 0)} 件，中度橙色工单 {level_counter.get(2, 0)} 件。"
        "本报表严格遵循个人信息保护原则，全部明细均已脱敏处理。"
    )

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "filters": {
            "start_date": str(start_date) if start_date else "不限",
            "end_date": str(end_date) if end_date else "不限",
            "exam_type_label": EXAM_TYPE_LABELS.get(exam_type or "", "全部（考公+考研）"),
            "warning_level_label": WARNING_LEVEL_LABELS.get(warning_level, "全部等级") if warning_level in (0, 1, 2, 3) else "全部等级",
        },
        "kpi": {
            "student_count": len(students),
            "ticket_count": total_tickets,
            "closed_count": closed_cnt,
            "close_rate": close_rate,
            "high_risk_count": level_counter.get(3, 0),
        },
        "summary_text": summary_text,
        "by_warning_level": [
            {"level": lvl, "name": WARNING_LEVEL_LABELS[lvl], "count": level_counter.get(lvl, 0)}
            for lvl in (0, 1, 2, 3)
        ],
        "by_ticket_status": [
            {"status": st, "name": TICKET_STATUS_LABELS[st], "count": status_counter.get(st, 0)}
            for st in range(7)
        ],
        "by_exam_stage": [
            {
                "exam_type": EXAM_TYPE_LABELS.get(et, et),
                "prep_stage": PREP_STAGE_LABELS.get(ps, ps),
                "count": cnt,
            }
            for (et, ps), cnt in sorted(cross_counter.items())
        ],
        "ticket_rows": [
            {
                "ticket_no": t.ticket_no,
                "student_masked": DataDesensitizer.mask_real_name(stu_map[t.student_id].real_name),
                "exam_type": EXAM_TYPE_LABELS.get(stu_map[t.student_id].exam_type or "", "未设置"),
                "prep_stage": PREP_STAGE_LABELS.get(stu_map[t.student_id].prep_stage or "", "未设置"),
                "warning_label": WARNING_LEVEL_LABELS.get(t.warning_level, ""),
                "status_label": TICKET_STATUS_LABELS.get(t.status, ""),
                "trigger_score": float(t.trigger_score) if t.trigger_score is not None else "",
                "created_at": t.created_at.strftime("%Y-%m-%d %H:%M") if t.created_at else "",
            }
            for t in tickets
        ],
    }


@router.get("/reports/summary", summary="生成多维统计分析总结报表")
async def get_report_summary(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    exam_type: str | None = Query(default=None),
    warning_level: int | None = Query(default=None),
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await _build_report_data(
        db, start_date=start_date, end_date=end_date, exam_type=exam_type, warning_level=warning_level
    )
    return ok(data=data, message="统计报表生成成功")


@router.get("/reports/export-csv", summary="导出 Excel 兼容 UTF-8-SIG 脱敏统计台账 CSV")
async def export_report_csv(
    request: Request,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    exam_type: str | None = Query(default=None),
    warning_level: int | None = Query(default=None),
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    data = await _build_report_data(
        db, start_date=start_date, end_date=end_date, exam_type=exam_type, warning_level=warning_level
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["面向考公考研群体的压力画像与心理预警系统 - 脱敏统计分析台账"])
    writer.writerow(["生成时间", data["generated_at"], "考试类型", data["filters"]["exam_type_label"], "预警等级", data["filters"]["warning_level_label"]])
    writer.writerow(["总结分析", data["summary_text"]])
    writer.writerow([])
    writer.writerow(["工单编号", "考生姓名(脱敏)", "考试类型", "备考阶段", "预警等级", "工单状态", "触发分值", "创建时间"])
    for row in data["ticket_rows"]:
        writer.writerow([
            row["ticket_no"], row["student_masked"], row["exam_type"], row["prep_stage"],
            row["warning_label"], row["status_label"], row["trigger_score"], row["created_at"],
        ])

    await write_audit_log(
        db,
        module_name="报表导出",
        action_type="export_report_csv",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_ticket",
        target_id="export",
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"rows": len(data["ticket_rows"]), "exam_type": exam_type},
        is_high_risk=True,
    )

    content = output.getvalue().encode("utf-8-sig")
    filename = f"stress_warning_report_{date.today().strftime('%Y%m%d')}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
