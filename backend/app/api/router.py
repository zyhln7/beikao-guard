"""API v1 总路由注册表。"""

from fastapi import APIRouter

from app.api.v1 import (
    admin_governance,
    admin_scales,
    admin_strategy,
    auth,
    demo,
    health,
    intervention,
    resources_and_messages,
    student_assessments,
    student_checkins,
    student_profile_view,
    student_study_logs,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(demo.router)
api_router.include_router(admin_governance.router)
api_router.include_router(admin_scales.router)
api_router.include_router(admin_strategy.router)
api_router.include_router(intervention.router)
api_router.include_router(resources_and_messages.router)
api_router.include_router(student_assessments.router)
api_router.include_router(student_checkins.router)
api_router.include_router(student_profile_view.router)
api_router.include_router(student_study_logs.router)
