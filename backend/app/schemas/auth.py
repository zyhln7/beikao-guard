"""认证授权与个人信息相关的 Pydantic v2 数据校验模型。"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """账号登录请求体。"""

    username: str = Field(..., min_length=2, max_length=64, description="登录账号")
    password: str = Field(..., min_length=4, max_length=64, description="登录密码")


class StudentRegisterRequest(BaseModel):
    """考生自主注册请求体（仅允许注册 student 角色）。"""

    username: str = Field(..., min_length=3, max_length=64, description="登录账号（唯一）")
    password: str = Field(..., min_length=6, max_length=64, description="登录密码（至少6位）")
    real_name: str = Field(..., min_length=2, max_length=64, description="真实姓名（展示自动脱敏）")
    nickname: str | None = Field(default=None, max_length=64, description="展示昵称")
    phone: str | None = Field(default=None, max_length=32, description="手机号码（展示自动脱敏）")
    exam_type: Literal["civil_service", "postgraduate"] = Field(
        ..., description="考试类型：civil_service-考公，postgraduate-考研"
    )
    prep_stage: Literal["early", "mid", "sprint"] = Field(
        default="early", description="备考阶段：early-早期准备，mid-中期复习，sprint-考前冲刺"
    )
    target_exam_date: date | None = Field(default=None, description="目标考试日期")
    privacy_level: Literal[0, 1, 2] = Field(
        default=1, description="隐私授权等级：0-私密，1-预警触发可见，2-完全授权"
    )


class PrivacyUpdateRequest(BaseModel):
    """考生隐私授权级别修改请求体。"""

    privacy_level: Literal[0, 1, 2] = Field(
        ..., description="隐私授权等级：0-私密，1-预警触发可见，2-完全授权"
    )


class ProfileUpdateRequest(BaseModel):
    """考生个人备考档案与联系方式更新请求体。"""

    nickname: str | None = Field(default=None, max_length=64, description="展示昵称")
    phone: str | None = Field(default=None, max_length=32, description="手机号码（展示自动脱敏）")
    exam_type: Literal["civil_service", "postgraduate"] | None = Field(
        default=None, description="考试类型：civil_service-考公，postgraduate-考研"
    )
    prep_stage: Literal["early", "mid", "sprint"] | None = Field(
        default=None, description="备考阶段：early-早期准备，mid-中期复习，sprint-考前冲刺"
    )
    target_exam_date: date | None = Field(default=None, description="目标考试日期")
    emergency_contact_name: str | None = Field(default=None, max_length=64, description="紧急联系人姓名")
    emergency_contact_phone: str | None = Field(default=None, max_length=32, description="紧急联系人手机号")


class UserProfileVO(BaseModel):
    """当前登录用户脱敏信息视图对象。"""

    id: int = Field(..., description="用户ID")
    username: str = Field(..., description="登录账号")
    real_name_masked: str = Field(..., description="脱敏后真实姓名（如 张*）")
    nickname: str | None = Field(default=None, description="昵称")
    phone_masked: str = Field(default="", description="脱敏后手机号（如 138****8001）")
    email_masked: str = Field(default="", description="脱敏后邮箱")
    role_code: str = Field(..., description="主角色编码")
    role_label: str = Field(..., description="主角色中文名称")
    exam_type: str | None = Field(default=None, description="考试类型编码")
    exam_type_label: str | None = Field(default=None, description="考试类型中文名称")
    prep_stage: str | None = Field(default=None, description="备考阶段编码")
    prep_stage_label: str | None = Field(default=None, description="备考阶段中文名称")
    target_exam_date: date | None = Field(default=None, description="目标考试日期")
    privacy_level: int = Field(..., description="隐私授权等级")
    privacy_level_label: str = Field(..., description="隐私授权中文说明")
    emergency_contact_name_masked: str | None = Field(default=None, description="脱敏后紧急联系人姓名")
    emergency_contact_phone_masked: str | None = Field(default=None, description="脱敏后紧急联系人电话")
    title_specialty: str | None = Field(default=None, description="咨询师职称或擅长方向")


class TokenResponse(BaseModel):
    """登录成功返回的令牌与用户概要模型。"""

    access_token: str = Field(..., description="JWT 访问令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(..., description="过期秒数")
    user: UserProfileVO = Field(..., description="脱敏后的当前用户信息")
