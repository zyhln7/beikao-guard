"""
自助调适资源与放松训练、管理端资源内容管理及站内消息精准推送接口模块。
"""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.core.exceptions import BusinessException
from app.core.response import ok
from app.db.session import get_db
from app.models.entities import (
    NotificationMessage,
    ResourceItem,
    ResourcePracticeLog,
    StressTag,
    SysUser,
    UserStressProfile,
)
from app.schemas.intervention import (
    AdminPushMessageRequest,
    ResourcePracticeRequest,
    ResourceSaveRequest,
)
from app.services.audit_service import write_audit_log

router = APIRouter(tags=["调适资源、课程管理与消息推送"])

TYPE_LABELS: dict[str, str] = {
    "audio": "放松音频",
    "article": "疏导文章",
    "exercise": "交互练习",
    "hotline": "心理援助热线",
}


def _serialize_resource(item: ResourceItem, recommended: bool = False) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "resource_type": item.resource_type,
        "resource_type_label": TYPE_LABELS.get(item.resource_type, item.resource_type),
        "category": item.category,
        "summary": item.summary or "",
        "content": item.content or "",
        "media_url": item.media_url or "",
        "duration_minutes": item.duration_minutes or 0,
        "bind_tags": item.bind_tags_json or [],
        "is_published": item.is_published,
        "view_count": item.view_count,
        "is_recommended": recommended,
    }


# ------------------------------------------------------------------
# 一、考生端：自助调适课程、标签精准推荐与放松练习打卡
# ------------------------------------------------------------------

@router.get("/student/resources", summary="获取调适课程与资源（按画像标签智能推荐排序）")
async def list_student_resources(
    resource_type: str | None = Query(default=None),
    category: str | None = Query(default=None),
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    # 获取考生最新画像命中的标签名，并反查对应的 tag_code
    latest_profile = (
        await db.execute(
            select(UserStressProfile)
            .where(UserStressProfile.user_id == current_user.id, UserStressProfile.is_deleted == 0)
            .order_by(desc(UserStressProfile.snapshot_date))
            .limit(1)
        )
    ).scalar_one_or_none()
    matched_tag_names = set(latest_profile.matched_tags_json or []) if latest_profile else set()
    tag_rows = (await db.execute(select(StressTag).where(StressTag.is_deleted == 0))).scalars().all()
    matched_codes = {t.tag_code for t in tag_rows if t.tag_name in matched_tag_names}

    stmt = select(ResourceItem).where(ResourceItem.is_published == 1, ResourceItem.is_deleted == 0)
    if resource_type:
        stmt = stmt.where(ResourceItem.resource_type == resource_type)
    if category:
        stmt = stmt.where(ResourceItem.category == category)
    rows = (await db.execute(stmt.order_by(desc(ResourceItem.view_count)))).scalars().all()

    items = []
    for r in rows:
        bind_set = set(r.bind_tags_json or [])
        is_rec = bool(bind_set & matched_codes)
        items.append(_serialize_resource(r, recommended=is_rec))

    # 援助热线置顶保障可及性，其次推荐匹配标签的内容
    items.sort(
        key=lambda x: (
            0 if x["resource_type"] == "hotline" else 1,
            0 if x["is_recommended"] else 1,
            -x["view_count"],
        )
    )
    return ok(
        data={
            "items": items,
            "matched_tags": list(matched_tag_names),
        }
    )


@router.post("/student/resources/{resource_id}/practice", summary="记录自助放松训练打卡")
async def record_practice(
    resource_id: int,
    body: ResourcePracticeRequest,
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = (
        await db.execute(
            select(ResourceItem).where(
                ResourceItem.id == resource_id, ResourceItem.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException("未找到该课程或资源", code=404)

    log = ResourcePracticeLog(
        user_id=current_user.id,
        resource_id=item.id,
        completed_minutes=body.completed_minutes,
        mood_after_score=body.mood_after_score,
        note=(body.note or "").strip() or None,
    )
    db.add(log)
    item.view_count += 1
    await db.commit()
    return ok(message="太棒了，本次放松练习已打卡记录！")


@router.get("/student/practices", summary="获取本人放松练习打卡历史与累计时长")
async def list_my_practices(
    current_user: SysUser = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(ResourcePracticeLog, ResourceItem.title)
            .join(ResourceItem, ResourceItem.id == ResourcePracticeLog.resource_id, isouter=True)
            .where(ResourcePracticeLog.user_id == current_user.id, ResourcePracticeLog.is_deleted == 0)
            .order_by(desc(ResourcePracticeLog.created_at))
            .limit(30)
        )
    ).all()
    total_minutes = sum(log.completed_minutes for log, _ in rows)
    return ok(
        data={
            "total_minutes": total_minutes,
            "total_count": len(rows),
            "items": [
                {
                    "id": log.id,
                    "resource_title": title or "放松练习",
                    "completed_minutes": log.completed_minutes,
                    "mood_after_score": log.mood_after_score,
                    "note": log.note or "",
                    "created_at": log.created_at.isoformat() if log.created_at else None,
                }
                for log, title in rows
            ],
        }
    )


# ------------------------------------------------------------------
# 二、管理端：干预资源与课程内容 CRUD
# ------------------------------------------------------------------

@router.get("/admin/resources", summary="管理端查询全部资源与课程内容")
async def admin_list_resources(
    resource_type: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(ResourceItem).where(ResourceItem.is_deleted == 0)
    if resource_type:
        stmt = stmt.where(ResourceItem.resource_type == resource_type)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        stmt = stmt.where((ResourceItem.title.like(kw)) | (ResourceItem.category.like(kw)))
    rows = (await db.execute(stmt.order_by(asc(ResourceItem.id)))).scalars().all()
    return ok(data={"items": [_serialize_resource(r) for r in rows], "total": len(rows)})


@router.post("/admin/resources", summary="新增调适资源或课程")
async def admin_create_resource(
    body: ResourceSaveRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = ResourceItem(
        title=body.title.strip(),
        resource_type=body.resource_type,
        category=body.category.strip(),
        summary=(body.summary or "").strip() or None,
        content=(body.content or "").strip() or None,
        media_url=(body.media_url or "").strip() or None,
        duration_minutes=body.duration_minutes,
        bind_tags_json=body.bind_tags,
        is_published=body.is_published,
        view_count=0,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    await write_audit_log(
        db,
        module_name="资源内容管理",
        action_type="create_resource",
        request_path=request.url.path,
        operator=current_user,
        target_table="resource_item",
        target_id=str(item.id),
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"title": item.title, "resource_type": item.resource_type},
    )
    return ok(data=_serialize_resource(item), message="资源内容已创建")


@router.put("/admin/resources/{resource_id}", summary="编辑调适资源或课程")
async def admin_update_resource(
    resource_id: int,
    body: ResourceSaveRequest,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = (
        await db.execute(
            select(ResourceItem).where(
                ResourceItem.id == resource_id, ResourceItem.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException("未找到该资源", code=404)

    item.title = body.title.strip()
    item.resource_type = body.resource_type
    item.category = body.category.strip()
    item.summary = (body.summary or "").strip() or None
    item.content = (body.content or "").strip() or None
    item.media_url = (body.media_url or "").strip() or None
    item.duration_minutes = body.duration_minutes
    item.bind_tags_json = body.bind_tags
    item.is_published = body.is_published
    await db.commit()
    await db.refresh(item)
    return ok(data=_serialize_resource(item), message="资源内容已更新")


@router.patch("/admin/resources/{resource_id}/publish", summary="上架或下架调适资源")
async def admin_toggle_publish(
    resource_id: int,
    is_published: int = Query(..., ge=0, le=1),
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = (
        await db.execute(
            select(ResourceItem).where(
                ResourceItem.id == resource_id, ResourceItem.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException("未找到该资源", code=404)

    item.is_published = is_published
    await db.commit()
    return ok(message="资源已上架" if is_published == 1 else "资源已下架")


@router.delete("/admin/resources/{resource_id}", summary="删除调适资源")
async def admin_delete_resource(
    resource_id: int,
    _: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    item = (
        await db.execute(
            select(ResourceItem).where(
                ResourceItem.id == resource_id, ResourceItem.is_deleted == 0
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException("未找到该资源", code=404)
    item.is_deleted = 1
    await db.commit()
    return ok(message="资源已删除")


# ------------------------------------------------------------------
# 三、全端站内消息中心与管理员标签精准推送
# ------------------------------------------------------------------

@router.get("/messages", summary="获取当前登录用户消息中心列表与未读数")
async def list_my_messages(
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(NotificationMessage)
            .where(
                NotificationMessage.user_id == current_user.id,
                NotificationMessage.is_deleted == 0,
            )
            .order_by(desc(NotificationMessage.created_at))
            .limit(40)
        )
    ).scalars().all()
    unread_count = int(
        (
            await db.execute(
                select(func.count(NotificationMessage.id)).where(
                    NotificationMessage.user_id == current_user.id,
                    NotificationMessage.is_read == 0,
                    NotificationMessage.is_deleted == 0,
                )
            )
        ).scalar_one()
    )
    return ok(
        data={
            "unread_count": unread_count,
            "items": [
                {
                    "id": m.id,
                    "msg_type": m.msg_type,
                    "title": m.title,
                    "content": m.content,
                    "is_read": bool(m.is_read),
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                }
                for m in rows
            ],
        }
    )


@router.patch("/messages/{msg_id}/read", summary="标记单条站内消息为已读")
async def mark_message_read(
    msg_id: int,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    msg = (
        await db.execute(
            select(NotificationMessage).where(
                NotificationMessage.id == msg_id,
                NotificationMessage.user_id == current_user.id,
                NotificationMessage.is_deleted == 0,
            )
        )
    ).scalar_one_or_none()
    if msg is None:
        raise BusinessException("未找到该消息", code=404)
    msg.is_read = 1
    await db.commit()
    return ok(message="已标为已读")


@router.post("/messages/read-all", summary="一键将全部站内消息标为已读")
async def mark_all_messages_read(
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = (
        await db.execute(
            select(NotificationMessage).where(
                NotificationMessage.user_id == current_user.id,
                NotificationMessage.is_read == 0,
                NotificationMessage.is_deleted == 0,
            )
        )
    ).scalars().all()
    for m in rows:
        m.is_read = 1
    await db.commit()
    return ok(message=f"已将 {len(rows)} 条未读消息标记为已读")


@router.post("/admin/messages/push", summary="管理员按画像标签或人群精准推送疏导消息")
async def admin_push_messages(
    body: AdminPushMessageRequest,
    request: Request,
    current_user: SysUser = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    target_ids: set[int] = set()
    if body.target_scope == "all_students":
        rows = (
            await db.execute(
                select(SysUser.id).where(
                    SysUser.role_code == "student", SysUser.status == 1, SysUser.is_deleted == 0
                )
            )
        ).scalars().all()
        target_ids = set(rows)
    else:
        subq = (
            select(
                UserStressProfile.user_id,
                func.max(UserStressProfile.snapshot_date).label("max_date"),
            )
            .where(UserStressProfile.is_deleted == 0)
            .group_by(UserStressProfile.user_id)
            .subquery()
        )
        profiles = (
            await db.execute(
                select(UserStressProfile).join(
                    subq,
                    (UserStressProfile.user_id == subq.c.user_id)
                    & (UserStressProfile.snapshot_date == subq.c.max_date),
                )
            )
        ).scalars().all()
        for p in profiles:
            if body.target_scope == "warning_students" and p.warning_level >= 1:
                target_ids.add(p.user_id)
            elif body.target_scope == "by_tag" and body.tag_name:
                if body.tag_name.strip() in (p.matched_tags_json or []):
                    target_ids.add(p.user_id)

    for uid in target_ids:
        db.add(
            NotificationMessage(
                user_id=uid,
                msg_type=body.msg_type,
                title=body.title.strip(),
                content=body.content.strip(),
                is_read=0,
                related_biz_type="admin_push",
            )
        )
    await db.commit()

    await write_audit_log(
        db,
        module_name="疏导内容推送",
        action_type="batch_push",
        request_path=request.url.path,
        operator=current_user,
        target_table="notification_message",
        target_id=body.target_scope,
        client_ip=request.client.host if request.client else "127.0.0.1",
        detail={"scope": body.target_scope, "tag_name": body.tag_name, "recipient_count": len(target_ids)},
    )
    return ok(data={"recipient_count": len(target_ids)}, message=f"已成功推送至 {len(target_ids)} 位考生")
