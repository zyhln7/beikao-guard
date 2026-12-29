"""
管理端【量表库与测评题库管理】接口模块。

核心约束：
- 仅系统管理员（admin）可访问；
- 已存在历史测评记录的量表禁止删除（提示停用或复制新版本），防止破坏历史统计溯源；
- 所有变更操作均写入操作审计日志 `audit_log`。
"""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import asc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.desensitize import WARNING_LEVEL_LABELS
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import (
    AssessmentRecord,
    ScaleInfo,
    ScaleNormRule,
    ScaleQuestion,
    SysUser,
)
from app.schemas.modules import (
    NormRuleSaveRequest,
    QuestionSaveRequest,
    ScaleCloneRequest,
    ScaleCreateRequest,
    ScaleStatusRequest,
    ScaleUpdateRequest,
)
from app.services.assessment_service import (
    DIMENSION_LABELS,
    calculate_scale_theoretical_bounds,
    increment_version_string,
)
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/admin", tags=["管理端-量表库与测评题库管理"])

CATEGORY_LABELS: dict[str, str] = {
    "stress": "感知压力",
    "anxiety": "焦虑筛查",
    "depression": "抑郁筛查",
}


async def _sync_scale_stats(db: AsyncSession, scale_id: int) -> None:
    """重新计算并同步量表的题目总数、理论最低/最高总分。"""
    questions = (
        await db.execute(
            select(ScaleQuestion).where(
                ScaleQuestion.scale_id == scale_id, ScaleQuestion.is_deleted == 0
            )
        )
    ).scalars().all()
    min_score, max_score = calculate_scale_theoretical_bounds(
        [{"options_json": q.options_json} for q in questions]
    )
    scale = (
        await db.execute(select(ScaleInfo).where(ScaleInfo.id == scale_id))
    ).scalar_one_or_none()
    if scale:
        scale.question_count = len(questions)
        scale.min_score = min_score
        scale.max_score = max_score


async def _count_scale_records(db: AsyncSession, scale_id: int) -> int:
    """统计指定量表下已存在的历史测评记录总数。"""
    return int(
        (
            await db.execute(
                select(func.count(AssessmentRecord.id)).where(
                    AssessmentRecord.scale_id == scale_id, AssessmentRecord.is_deleted == 0
                )
            )
        ).scalar_one()
    )


def _serialize_scale(scale: ScaleInfo, record_count: int) -> dict:
    return {
        "id": scale.id,
        "scale_code": scale.scale_code,
        "scale_name": scale.scale_name,
        "version": scale.version,
        "category": scale.category,
        "category_label": CATEGORY_LABELS.get(scale.category, scale.category),
        "description": scale.description or "",
        "question_count": scale.question_count,
        "min_score": scale.min_score,
        "max_score": scale.max_score,
        "estimate_minutes": scale.estimate_minutes,
        "is_enabled": scale.is_enabled,
        "sort_order": scale.sort_order,
        "record_count": record_count,
        "can_delete": record_count == 0,
        "updated_at": scale.updated_at.isoformat() if scale.updated_at else None,
    }


def _serialize_question(q: ScaleQuestion) -> dict:
    return {
        "id": q.id,
        "scale_id": q.scale_id,
        "question_no": q.question_no,
        "content": q.content,
        "dimension": q.dimension or "load",
        "dimension_label": DIMENSION_LABELS.get(q.dimension or "load", q.dimension or "未映射"),
        "options": q.options_json or [],
        "is_reverse": q.is_reverse,
        "is_crisis_item": q.is_crisis_item,
        "crisis_threshold": q.crisis_threshold,
    }


def _serialize_norm(n: ScaleNormRule) -> dict:
    return {
        "id": n.id,
        "scale_id": n.scale_id,
        "level_name": n.level_name,
        "min_score": n.min_score,
        "max_score": n.max_score,
        "warning_level": n.warning_level,
        "warning_label": WARNING_LEVEL_LABELS.get(n.warning_level, "未知"),
        "interpretation": n.interpretation,
        "suggestion": n.suggestion,
    }


@router.get("/scales", summary="查询心理量表库列表")
async def list_scales(
    keyword: str | None = Query(default=None, description="按名称或编码模糊查询"),
    category: str | None = Query(default=None, description="按分类筛选"),
    is_enabled: int | None = Query(default=None, description="启用状态筛选：0/1"),
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """获取全部心理量表及各自关联的历史测评记录数。"""
    stmt = select(ScaleInfo).where(ScaleInfo.is_deleted == 0)
    if category:
        stmt = stmt.where(ScaleInfo.category == category)
    if is_enabled in (0, 1):
        stmt = stmt.where(ScaleInfo.is_enabled == is_enabled)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        stmt = stmt.where((ScaleInfo.scale_name.like(kw)) | (ScaleInfo.scale_code.like(kw)))
    stmt = stmt.order_by(asc(ScaleInfo.sort_order), asc(ScaleInfo.id))

    scales = (await db.execute(stmt)).scalars().all()
    items = []
    for scale in scales:
        cnt = await _count_scale_records(db, scale.id)
        items.append(_serialize_scale(scale, cnt))
    return ok(data={"items": items, "total": len(items)}, message="量表列表查询成功")


@router.post("/scales", summary="新增心理量表")
async def create_scale(
    body: ScaleCreateRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """新增量表主记录（编码 + 版本号唯一）。"""
    code = body.scale_code.strip().upper()
    ver = body.version.strip()
    dup = (
        await db.execute(
            select(ScaleInfo.id).where(
                ScaleInfo.scale_code == code,
                ScaleInfo.version == ver,
                ScaleInfo.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise BusinessException(f"量表 {code}（版本 {ver}）已存在，请调整版本号", code=409)

    scale = ScaleInfo(
        scale_code=code,
        scale_name=body.scale_name.strip(),
        version=ver,
        category=body.category,
        description=(body.description or "").strip() or None,
        estimate_minutes=body.estimate_minutes,
        sort_order=body.sort_order,
        is_enabled=1,
    )
    db.add(scale)
    await db.commit()
    await db.refresh(scale)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="create_scale",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_info",
        target_id=str(scale.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_code": code, "version": ver},
    )
    return ok(data=_serialize_scale(scale, 0), message="心理量表创建成功")


@router.get("/scales/{scale_id}", summary="获取量表详情（含全部题目与常模解读区间）")
async def get_scale_detail(
    scale_id: int,
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """查询量表主信息、所有有效题目与常模解读规则。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("未找到指定的心理量表", code=404)

    questions = (
        await db.execute(
            select(ScaleQuestion)
            .where(ScaleQuestion.scale_id == scale_id, ScaleQuestion.is_deleted == 0)
            .order_by(asc(ScaleQuestion.question_no))
        )
    ).scalars().all()
    norms = (
        await db.execute(
            select(ScaleNormRule)
            .where(ScaleNormRule.scale_id == scale_id, ScaleNormRule.is_deleted == 0)
            .order_by(asc(ScaleNormRule.min_score))
        )
    ).scalars().all()
    rec_cnt = await _count_scale_records(db, scale_id)

    return ok(
        data={
            "scale": _serialize_scale(scale, rec_cnt),
            "questions": [_serialize_question(q) for q in questions],
            "norms": [_serialize_norm(n) for n in norms],
        },
        message="量表详情获取成功",
    )


@router.put("/scales/{scale_id}", summary="修改心理量表基础信息")
async def update_scale(
    scale_id: int,
    body: ScaleUpdateRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """编辑量表名称、版本号、分类、指导语、耗时及排序。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("未找到指定的心理量表", code=404)

    new_ver = body.version.strip()
    if new_ver != scale.version:
        dup = (
            await db.execute(
                select(ScaleInfo.id).where(
                    ScaleInfo.scale_code == scale.scale_code,
                    ScaleInfo.version == new_ver,
                    ScaleInfo.id != scale_id,
                    ScaleInfo.is_deleted == 0,
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise BusinessException(f"版本号 {new_ver} 已被同编码量表占用", code=409)

    scale.scale_name = body.scale_name.strip()
    scale.version = new_ver
    scale.category = body.category
    scale.description = (body.description or "").strip() or None
    scale.estimate_minutes = body.estimate_minutes
    scale.sort_order = body.sort_order
    await db.commit()
    await db.refresh(scale)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="update_scale",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_info",
        target_id=str(scale_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_code": scale.scale_code, "version": new_ver},
    )
    cnt = await _count_scale_records(db, scale_id)
    return ok(data=_serialize_scale(scale, cnt), message="量表信息已更新")


@router.patch("/scales/{scale_id}/status", summary="启用或停用心理量表")
async def toggle_scale_status(
    scale_id: int,
    body: ScaleStatusRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """切换量表启用状态，停用后考生端将不再展示该量表。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("未找到指定的心理量表", code=404)

    scale.is_enabled = body.is_enabled
    await db.commit()
    await db.refresh(scale)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="toggle_scale_status",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_info",
        target_id=str(scale_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"is_enabled": body.is_enabled},
    )
    cnt = await _count_scale_records(db, scale_id)
    msg = "量表已启用" if body.is_enabled == 1 else "量表已停用"
    return ok(data=_serialize_scale(scale, cnt), message=msg)


@router.post("/scales/{scale_id}/clone", summary="复制量表并生成新版本（含全部题目与常模）")
async def clone_scale_version(
    scale_id: int,
    body: ScaleCloneRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """深拷贝量表主信息、题目与常模区间为新版本，用于安全迭代已有历史记录的量表。"""
    source = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if source is None:
        raise BusinessException("未找到源心理量表", code=404)

    target_version = (body.new_version or "").strip() or increment_version_string(source.version)
    while True:
        exists = (
            await db.execute(
                select(ScaleInfo.id).where(
                    ScaleInfo.scale_code == source.scale_code,
                    ScaleInfo.version == target_version,
                )
            )
        ).scalar_one_or_none()
        if exists is None:
            break
        if body.new_version:
            raise BusinessException(f"目标版本号 {target_version} 已存在，请更换", code=409)
        target_version = increment_version_string(target_version)

    new_scale = ScaleInfo(
        scale_code=source.scale_code,
        scale_name=(body.new_name or "").strip() or source.scale_name,
        version=target_version,
        category=source.category,
        description=source.description,
        question_count=source.question_count,
        min_score=source.min_score,
        max_score=source.max_score,
        estimate_minutes=source.estimate_minutes,
        is_enabled=0,  # 新复制版本默认草稿停用，校对后再启用
        sort_order=source.sort_order + 1,
    )
    db.add(new_scale)
    await db.flush()

    old_questions = (
        await db.execute(
            select(ScaleQuestion).where(
                ScaleQuestion.scale_id == scale_id, ScaleQuestion.is_deleted == 0
            )
        )
    ).scalars().all()
    for q in old_questions:
        db.add(
            ScaleQuestion(
                scale_id=new_scale.id,
                question_no=q.question_no,
                content=q.content,
                dimension=q.dimension,
                options_json=q.options_json,
                is_reverse=q.is_reverse,
                is_crisis_item=q.is_crisis_item,
                crisis_threshold=q.crisis_threshold,
            )
        )

    old_norms = (
        await db.execute(
            select(ScaleNormRule).where(
                ScaleNormRule.scale_id == scale_id, ScaleNormRule.is_deleted == 0
            )
        )
    ).scalars().all()
    for n in old_norms:
        db.add(
            ScaleNormRule(
                scale_id=new_scale.id,
                level_name=n.level_name,
                min_score=n.min_score,
                max_score=n.max_score,
                warning_level=n.warning_level,
                interpretation=n.interpretation,
                suggestion=n.suggestion,
            )
        )

    await db.commit()
    await db.refresh(new_scale)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="clone_scale",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_info",
        target_id=str(new_scale.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"source_id": scale_id, "new_version": target_version},
    )
    return ok(
        data=_serialize_scale(new_scale, 0),
        message=f"已复制生成新版本 v{target_version}（默认停用草稿，校对后可启用）",
    )


@router.delete("/scales/{scale_id}", summary="删除无历史测评记录的量表")
async def delete_scale(
    scale_id: int,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """逻辑删除量表；若已存在历史测评记录则拒绝删除。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("未找到指定的心理量表", code=404)

    rec_cnt = await _count_scale_records(db, scale_id)
    if rec_cnt > 0:
        raise BusinessException(
            f"该量表已有 {rec_cnt} 条历史测评记录，禁止删除，请改为停用或复制新版本",
            code=409,
        )

    scale.is_deleted = 1
    await db.commit()

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="delete_scale",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_info",
        target_id=str(scale_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_code": scale.scale_code, "version": scale.version},
        is_high_risk=True,
    )
    return ok(message="量表已删除")


@router.post("/scales/{scale_id}/questions", summary="为指定量表新增题目")
async def add_question(
    scale_id: int,
    body: QuestionSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """新增量表题目并自动重算题数与理论总分区间。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("未找到指定的心理量表", code=404)

    dup = (
        await db.execute(
            select(ScaleQuestion.id).where(
                ScaleQuestion.scale_id == scale_id,
                ScaleQuestion.question_no == body.question_no,
                ScaleQuestion.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise BusinessException(f"题号 {body.question_no} 已存在，请使用其他题号", code=409)

    q = ScaleQuestion(
        scale_id=scale_id,
        question_no=body.question_no,
        content=body.content.strip(),
        dimension=body.dimension,
        options_json=[opt.model_dump() for opt in body.options],
        is_reverse=body.is_reverse,
        is_crisis_item=body.is_crisis_item,
        crisis_threshold=body.crisis_threshold,
    )
    db.add(q)
    await db.flush()
    await _sync_scale_stats(db, scale_id)
    await db.commit()
    await db.refresh(q)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="add_question",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_question",
        target_id=str(q.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_id": scale_id, "question_no": body.question_no},
    )
    return ok(data=_serialize_question(q), message="题目添加成功")


@router.put("/questions/{question_id}", summary="编辑量表题目及选项分值")
async def update_question(
    question_id: int,
    body: QuestionSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新题目文案、选项分值、映射维度、反向计分与危机筛查配置。"""
    q = (
        await db.execute(
            select(ScaleQuestion).where(
                ScaleQuestion.id == question_id, ScaleQuestion.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if q is None:
        raise BusinessException("未找到指定的量表题目", code=404)

    if body.question_no != q.question_no:
        dup = (
            await db.execute(
                select(ScaleQuestion.id).where(
                    ScaleQuestion.scale_id == q.scale_id,
                    ScaleQuestion.question_no == body.question_no,
                    ScaleQuestion.id != question_id,
                    ScaleQuestion.is_deleted == 0,
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise BusinessException(f"题号 {body.question_no} 已被其他题目使用", code=409)

    q.question_no = body.question_no
    q.content = body.content.strip()
    q.dimension = body.dimension
    q.options_json = [opt.model_dump() for opt in body.options]
    q.is_reverse = body.is_reverse
    q.is_crisis_item = body.is_crisis_item
    q.crisis_threshold = body.crisis_threshold
    await db.flush()
    await _sync_scale_stats(db, q.scale_id)
    await db.commit()
    await db.refresh(q)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="update_question",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_question",
        target_id=str(question_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_id": q.scale_id, "question_no": body.question_no},
    )
    return ok(data=_serialize_question(q), message="题目配置已保存")


@router.delete("/questions/{question_id}", summary="删除无历史测评量表的题目")
async def delete_question(
    question_id: int,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """删除题目；若所属量表已有历史测评记录则禁止删除。"""
    q = (
        await db.execute(
            select(ScaleQuestion).where(
                ScaleQuestion.id == question_id, ScaleQuestion.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if q is None:
        raise BusinessException("未找到指定的量表题目", code=404)

    rec_cnt = await _count_scale_records(db, q.scale_id)
    if rec_cnt > 0:
        raise BusinessException(
            f"所属量表已有 {rec_cnt} 条历史测评记录，禁止删题，请先复制为新版本后再调整",
            code=409,
        )

    q.is_deleted = 1
    await db.flush()
    await _sync_scale_stats(db, q.scale_id)
    await db.commit()

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="delete_question",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_question",
        target_id=str(question_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_id": q.scale_id},
    )
    return ok(message="题目已删除")


@router.post("/scales/{scale_id}/norms", summary="新增量表常模解读区间")
async def add_norm_rule(
    scale_id: int,
    body: NormRuleSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """为指定量表新增评分区间解读与建议模板。"""
    scale = (
        await db.execute(
            select(ScaleInfo).where(ScaleInfo.id == scale_id, ScaleInfo.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if scale is None:
        raise BusinessException("未找到指定的心理量表", code=404)

    norm = ScaleNormRule(
        scale_id=scale_id,
        level_name=body.level_name.strip(),
        min_score=body.min_score,
        max_score=body.max_score,
        warning_level=body.warning_level,
        interpretation=body.interpretation.strip(),
        suggestion=body.suggestion.strip(),
    )
    db.add(norm)
    await db.commit()
    await db.refresh(norm)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="add_norm_rule",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_norm_rule",
        target_id=str(norm.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scale_id": scale_id, "level_name": body.level_name},
    )
    return ok(data=_serialize_norm(norm), message="常模区间添加成功")


@router.put("/norms/{norm_id}", summary="编辑量表常模解读区间")
async def update_norm_rule(
    norm_id: int,
    body: NormRuleSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新常模区间分数范围、风险等级与温和解读文案。"""
    norm = (
        await db.execute(
            select(ScaleNormRule).where(
                ScaleNormRule.id == norm_id, ScaleNormRule.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if norm is None:
        raise BusinessException("未找到指定的常模解读规则", code=404)

    norm.level_name = body.level_name.strip()
    norm.min_score = body.min_score
    norm.max_score = body.max_score
    norm.warning_level = body.warning_level
    norm.interpretation = body.interpretation.strip()
    norm.suggestion = body.suggestion.strip()
    await db.commit()
    await db.refresh(norm)

    await write_audit_log(
        db,
        module_name="量表库管理",
        action_type="update_norm_rule",
        request_path=request.url.path,
        operator=current_user,
        target_table="scale_norm_rule",
        target_id=str(norm_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"level_name": body.level_name, "warning_level": body.warning_level},
    )
    return ok(data=_serialize_norm(norm), message="常模区间已保存")


@router.delete("/norms/{norm_id}", summary="删除量表常模解读区间")
async def delete_norm_rule(
    norm_id: int,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """逻辑删除指定常模区间规则。"""
    norm = (
        await db.execute(
            select(ScaleNormRule).where(
                ScaleNormRule.id == norm_id, ScaleNormRule.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if norm is None:
        raise BusinessException("未找到指定的常模解读规则", code=404)

    norm.is_deleted = 1
    await db.commit()
    return ok(message="常模区间已删除")
