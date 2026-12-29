"""
管理端【评分模型与测评规则配置】、【预警阈值与分级策略配置】与【压力画像标签体系管理】接口模块。

所有配置修改均严格记录操作审计日志 `audit_log`，确保策略调整可追溯。
"""

from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.core.desensitize import WARNING_LEVEL_LABELS
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import (
    ScaleInfo,
    ScaleNormRule,
    ScoringModelConfig,
    StressTag,
    SysUser,
    WarningRule,
)
from app.schemas.strategy import (
    EnableStatusRequest,
    ScoringModelUpdateRequest,
    ScoringSimulateRequest,
    StressTagSaveRequest,
    WarningRuleSaveRequest,
)
from app.services.audit_service import write_audit_log
from app.services.profile_engine import (
    build_actionable_suggestions,
    compute_overall_score,
    evaluate_warning_level_pure,
    load_active_scoring_model,
)

router = APIRouter(prefix="/admin", tags=["管理端-评分模型、预警策略与标签体系"])

TAG_CATEGORY_LABELS: dict[str, str] = {
    "emotion": "情绪体验",
    "sleep": "生理作息",
    "cognition": "认知归因",
    "stage": "考期特征",
}


def _serialize_warning_rule(r: WarningRule) -> dict:
    return {
        "id": r.id,
        "rule_code": r.rule_code,
        "rule_name": r.rule_name,
        "warning_level": r.warning_level,
        "warning_label": WARNING_LEVEL_LABELS.get(r.warning_level, "未知"),
        "score_min": float(r.score_min),
        "score_max": float(r.score_max),
        "window_days": r.window_days,
        "consecutive_days": r.consecutive_days,
        "is_veto_rule": r.is_veto_rule,
        "condition_json": r.condition_json or {},
        "auto_action": r.auto_action,
        "care_message_template": r.care_message_template,
        "is_enabled": r.is_enabled,
    }


def _serialize_tag(t: StressTag) -> dict:
    return {
        "id": t.id,
        "tag_code": t.tag_code,
        "tag_name": t.tag_name,
        "category": t.category,
        "category_label": TAG_CATEGORY_LABELS.get(t.category, t.category),
        "description": t.description or "",
        "rule_json": t.rule_json or {},
        "weight": float(t.weight),
        "risk_hint_level": t.risk_hint_level,
        "risk_hint_label": WARNING_LEVEL_LABELS.get(t.risk_hint_level, "未知"),
        "is_enabled": t.is_enabled,
    }


# ------------------------------------------------------------------
# 一、评分模型与测评规则配置
# ------------------------------------------------------------------

@router.get("/scoring-model", summary="获取当前启用的五维评分模型与常模规则概览")
async def get_scoring_model(
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """返回当前五维权重、主客观融合比以及已启用量表的常模规则摘要。"""
    model = await load_active_scoring_model(db)
    scales = (
        await db.execute(
            select(ScaleInfo)
            .where(ScaleInfo.is_deleted == 0)
            .order_by(asc(ScaleInfo.sort_order), asc(ScaleInfo.id))
        )
    ).scalars().all()
    norm_overview = []
    for s in scales:
        norms = (
            await db.execute(
                select(ScaleNormRule)
                .where(ScaleNormRule.scale_id == s.id, ScaleNormRule.is_deleted == 0)
                .order_by(asc(ScaleNormRule.min_score))
            )
        ).scalars().all()
        norm_overview.append(
            {
                "scale_id": s.id,
                "scale_code": s.scale_code,
                "scale_name": s.scale_name,
                "version": s.version,
                "is_enabled": s.is_enabled,
                "norms": [
                    {
                        "level_name": n.level_name,
                        "range": f"{n.min_score}~{n.max_score}",
                        "warning_level": n.warning_level,
                        "warning_label": WARNING_LEVEL_LABELS.get(n.warning_level, "未知"),
                    }
                    for n in norms
                ],
            }
        )

    return ok(
        data={"model": model, "scale_norms": norm_overview},
        message="评分模型与测评规则获取成功",
    )


@router.put("/scoring-model", summary="更新五维压力画像评分模型权重与融合比例")
async def update_scoring_model(
    body: ScoringModelUpdateRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """持久化更新五维权重配置（五维之和与主客观融合比之和均须为 1.00）。"""
    row = (
        await db.execute(
            select(ScoringModelConfig)
            .where(ScoringModelConfig.is_active == 1, ScoringModelConfig.is_deleted == 0)
            .limit(1)
        )
    ).scalar_one_or_none()

    before_snapshot = None
    if row is None:
        row = ScoringModelConfig(
            model_code="DEFAULT_PROFILE_MODEL",
            model_name=body.model_name.strip(),
            weight_load=Decimal(str(round(body.weight_load, 2))),
            weight_time=Decimal(str(round(body.weight_time, 2))),
            weight_efficacy=Decimal(str(round(body.weight_efficacy, 2))),
            weight_soma=Decimal(str(round(body.weight_soma, 2))),
            weight_support=Decimal(str(round(body.weight_support, 2))),
            scale_blend_ratio=Decimal(str(round(body.scale_blend_ratio, 2))),
            behavior_blend_ratio=Decimal(str(round(body.behavior_blend_ratio, 2))),
            formula_note=(body.formula_note or "").strip() or None,
            is_active=1,
        )
        db.add(row)
    else:
        before_snapshot = {
            "weight_load": float(row.weight_load),
            "weight_time": float(row.weight_time),
            "weight_efficacy": float(row.weight_efficacy),
            "weight_soma": float(row.weight_soma),
            "weight_support": float(row.weight_support),
            "scale_blend_ratio": float(row.scale_blend_ratio),
        }
        row.model_name = body.model_name.strip()
        row.weight_load = Decimal(str(round(body.weight_load, 2)))
        row.weight_time = Decimal(str(round(body.weight_time, 2)))
        row.weight_efficacy = Decimal(str(round(body.weight_efficacy, 2)))
        row.weight_soma = Decimal(str(round(body.weight_soma, 2)))
        row.weight_support = Decimal(str(round(body.weight_support, 2)))
        row.scale_blend_ratio = Decimal(str(round(body.scale_blend_ratio, 2)))
        row.behavior_blend_ratio = Decimal(str(round(body.behavior_blend_ratio, 2)))
        row.formula_note = (body.formula_note or "").strip() or row.formula_note

    await db.commit()
    await db.refresh(row)

    await write_audit_log(
        db,
        module_name="评分模型配置",
        action_type="update_scoring_model",
        request_path=request.url.path,
        operator=current_user,
        target_table="scoring_model_config",
        target_id=str(row.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"before": before_snapshot, "after": body.model_dump()},
        is_high_risk=True,
    )

    return ok(data=await load_active_scoring_model(db), message="评分模型权重已更新生效")


@router.post("/scoring-model/simulate", summary="评分模型与预警规则在线试算沙盒")
async def simulate_scoring(
    body: ScoringSimulateRequest,
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """使用当前生效的权重与预警规则试算模拟输入，实时展示计算结果。"""
    model = await load_active_scoring_model(db)
    dims = {
        "dim_academic_load": body.dim_academic_load,
        "dim_time_anxiety": body.dim_time_anxiety,
        "dim_self_efficacy": body.dim_self_efficacy,
        "dim_somatic_symptom": body.dim_somatic_symptom,
        "dim_social_support": body.dim_social_support,
    }
    overall_score = compute_overall_score(dims, model)

    rules = (
        await db.execute(
            select(WarningRule).where(WarningRule.is_enabled == 1, WarningRule.is_deleted == 0)
        )
    ).scalars().all()
    warning_eval = evaluate_warning_level_pure(
        overall_score=overall_score,
        consecutive_rise_days=body.consecutive_rise_days,
        sleep_abnormal_days=body.sleep_abnormal_days,
        crisis_triggered=body.crisis_triggered,
        warning_rules=[_serialize_warning_rule(r) for r in rules],
    )
    suggestions = build_actionable_suggestions(
        dims, warning_eval["warning_level"], body.crisis_triggered
    )
    return ok(
        data={
            "overall_score": overall_score,
            "warning_level": warning_eval["warning_level"],
            "warning_label": WARNING_LEVEL_LABELS.get(warning_eval["warning_level"], "未知"),
            "rule_name": warning_eval["rule_name"],
            "reason": warning_eval["reason"],
            "auto_action": warning_eval["auto_action"],
            "care_message": warning_eval["care_message"],
            "suggestions": suggestions,
        },
        message="试算完成",
    )


# ------------------------------------------------------------------
# 二、预警阈值与分级策略配置
# ------------------------------------------------------------------

@router.get("/warning-rules", summary="查询全部动态分级预警规则")
async def list_warning_rules(
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """按预警等级升序返回全部策略规则。"""
    rows = (
        await db.execute(
            select(WarningRule)
            .where(WarningRule.is_deleted == 0)
            .order_by(asc(WarningRule.warning_level), asc(WarningRule.id))
        )
    ).scalars().all()
    return ok(data={"items": [_serialize_warning_rule(r) for r in rows], "total": len(rows)})


@router.post("/warning-rules", summary="新增动态预警规则")
async def create_warning_rule(
    body: WarningRuleSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """新增一条分级预警策略。"""
    code = body.rule_code.strip().upper()
    dup = (
        await db.execute(select(WarningRule.id).where(WarningRule.rule_code == code))
    ).scalar_one_or_none()
    if dup is not None:
        raise BusinessException(f"规则编码 {code} 已存在", code=409)

    rule = WarningRule(
        rule_code=code,
        rule_name=body.rule_name.strip(),
        warning_level=body.warning_level,
        score_min=Decimal(str(body.score_min)),
        score_max=Decimal(str(body.score_max)),
        window_days=body.window_days,
        consecutive_days=body.consecutive_days,
        is_veto_rule=body.is_veto_rule,
        condition_json=body.condition_json or {},
        auto_action=body.auto_action.strip(),
        care_message_template=body.care_message_template.strip(),
        is_enabled=1,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)

    await write_audit_log(
        db,
        module_name="预警策略配置",
        action_type="create_warning_rule",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_rule",
        target_id=str(rule.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"rule_code": code, "warning_level": body.warning_level},
        is_high_risk=True,
    )
    return ok(data=_serialize_warning_rule(rule), message="预警规则已创建")


@router.put("/warning-rules/{rule_id}", summary="编辑动态预警规则阈值与响应动作")
async def update_warning_rule(
    rule_id: int,
    body: WarningRuleSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """修改预警规则区间、滑动窗口天数、一票否决标记及关怀文案。"""
    rule = (
        await db.execute(
            select(WarningRule).where(WarningRule.id == rule_id, WarningRule.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if rule is None:
        raise BusinessException("未找到指定的预警规则", code=404)

    before = {"score_min": float(rule.score_min), "score_max": float(rule.score_max), "is_veto_rule": rule.is_veto_rule}
    rule.rule_name = body.rule_name.strip()
    rule.warning_level = body.warning_level
    rule.score_min = Decimal(str(body.score_min))
    rule.score_max = Decimal(str(body.score_max))
    rule.window_days = body.window_days
    rule.consecutive_days = body.consecutive_days
    rule.is_veto_rule = body.is_veto_rule
    rule.condition_json = body.condition_json or {}
    rule.auto_action = body.auto_action.strip()
    rule.care_message_template = body.care_message_template.strip()
    await db.commit()
    await db.refresh(rule)

    await write_audit_log(
        db,
        module_name="预警策略配置",
        action_type="update_warning_rule",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_rule",
        target_id=str(rule_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"before": before, "after": {"score_min": body.score_min, "score_max": body.score_max, "is_veto_rule": body.is_veto_rule}},
        is_high_risk=True,
    )
    return ok(data=_serialize_warning_rule(rule), message="预警规则已更新生效")


@router.patch("/warning-rules/{rule_id}/status", summary="启用或停用指定预警规则")
async def toggle_warning_rule(
    rule_id: int,
    body: EnableStatusRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """切换预警规则启用状态。"""
    rule = (
        await db.execute(
            select(WarningRule).where(WarningRule.id == rule_id, WarningRule.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if rule is None:
        raise BusinessException("未找到指定的预警规则", code=404)

    rule.is_enabled = body.is_enabled
    await db.commit()
    await db.refresh(rule)

    await write_audit_log(
        db,
        module_name="预警策略配置",
        action_type="toggle_warning_rule",
        request_path=request.url.path,
        operator=current_user,
        target_table="warning_rule",
        target_id=str(rule_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"is_enabled": body.is_enabled},
        is_high_risk=True,
    )
    return ok(
        data=_serialize_warning_rule(rule),
        message="预警规则已启用" if body.is_enabled == 1 else "预警规则已停用",
    )


# ------------------------------------------------------------------
# 三、压力画像标签体系管理
# ------------------------------------------------------------------

@router.get("/tags", summary="查询压力画像标签体系列表")
async def list_stress_tags(
    category: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    is_enabled: int | None = Query(default=None),
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """支持按分类、关键词与启停状态筛选画像标签。"""
    stmt = select(StressTag).where(StressTag.is_deleted == 0)
    if category:
        stmt = stmt.where(StressTag.category == category)
    if is_enabled in (0, 1):
        stmt = stmt.where(StressTag.is_enabled == is_enabled)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        stmt = stmt.where((StressTag.tag_name.like(kw)) | (StressTag.tag_code.like(kw)))
    stmt = stmt.order_by(asc(StressTag.category), asc(StressTag.id))

    rows = (await db.execute(stmt)).scalars().all()
    return ok(data={"items": [_serialize_tag(t) for t in rows], "total": len(rows)})


@router.post("/tags", summary="新增压力画像标签")
async def create_stress_tag(
    body: StressTagSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """新增压力画像标签与触发规则 JSON。"""
    code = body.tag_code.strip().lower()
    dup = (await db.execute(select(StressTag.id).where(StressTag.tag_code == code))).scalar_one_or_none()
    if dup is not None:
        raise BusinessException(f"标签编码 {code} 已存在", code=409)

    tag = StressTag(
        tag_code=code,
        tag_name=body.tag_name.strip(),
        category=body.category,
        description=(body.description or "").strip() or None,
        rule_json=body.rule_json or {},
        weight=Decimal(str(round(body.weight, 2))),
        risk_hint_level=body.risk_hint_level,
        is_enabled=1,
    )
    db.add(tag)
    await db.commit()
    await db.refresh(tag)

    await write_audit_log(
        db,
        module_name="画像标签管理",
        action_type="create_tag",
        request_path=request.url.path,
        operator=current_user,
        target_table="stress_tag",
        target_id=str(tag.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"tag_code": code, "tag_name": body.tag_name},
    )
    return ok(data=_serialize_tag(tag), message="画像标签创建成功")


@router.put("/tags/{tag_id}", summary="编辑压力画像标签及触发规则")
async def update_stress_tag(
    tag_id: int,
    body: StressTagSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """更新画像标签分类、权重、风险提示级别与规则 JSON。"""
    tag = (
        await db.execute(
            select(StressTag).where(StressTag.id == tag_id, StressTag.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if tag is None:
        raise BusinessException("未找到指定的画像标签", code=404)

    tag.tag_name = body.tag_name.strip()
    tag.category = body.category
    tag.description = (body.description or "").strip() or None
    tag.rule_json = body.rule_json or {}
    tag.weight = Decimal(str(round(body.weight, 2)))
    tag.risk_hint_level = body.risk_hint_level
    await db.commit()
    await db.refresh(tag)

    await write_audit_log(
        db,
        module_name="画像标签管理",
        action_type="update_tag",
        request_path=request.url.path,
        operator=current_user,
        target_table="stress_tag",
        target_id=str(tag_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"tag_name": body.tag_name, "weight": body.weight},
    )
    return ok(data=_serialize_tag(tag), message="画像标签已更新")


@router.patch("/tags/{tag_id}/status", summary="启用或停用压力画像标签")
async def toggle_stress_tag(
    tag_id: int,
    body: EnableStatusRequest,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """切换标签启停状态。"""
    tag = (
        await db.execute(
            select(StressTag).where(StressTag.id == tag_id, StressTag.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if tag is None:
        raise BusinessException("未找到指定的画像标签", code=404)

    tag.is_enabled = body.is_enabled
    await db.commit()
    await db.refresh(tag)
    return ok(
        data=_serialize_tag(tag),
        message="标签已启用" if body.is_enabled == 1 else "标签已停用",
    )


@router.delete("/tags/{tag_id}", summary="逻辑删除压力画像标签")
async def delete_stress_tag(
    tag_id: int,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """删除指定画像标签（逻辑删除，历史快照标签名不受影响）。"""
    tag = (
        await db.execute(
            select(StressTag).where(StressTag.id == tag_id, StressTag.is_deleted == 0)
        )
    ).scalar_one_or_none()
    if tag is None:
        raise BusinessException("未找到指定的画像标签", code=404)

    tag.is_deleted = 1
    await db.commit()

    await write_audit_log(
        db,
        module_name="画像标签管理",
        action_type="delete_tag",
        request_path=request.url.path,
        operator=current_user,
        target_table="stress_tag",
        target_id=str(tag_id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"tag_code": tag.tag_code},
    )
    return ok(message="标签已删除")
