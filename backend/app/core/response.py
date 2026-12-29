"""
统一 API 响应格式封装模块。

所有后端接口统一返回 `{code, message, data, timestamp}` JSON 结构：
- `code == 200` 表示业务处理成功；
- 非 200 状态码表示参数校验失败、未认证、无权限或业务异常；
- `message` 严格使用清晰、友好的简体中文描述。
"""

from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


def current_timestamp_str() -> str:
    """生成 ISO 8601 格式的当前 UTC+8/UTC 时间戳字符串。"""
    return datetime.now(timezone.utc).isoformat()


class ApiResponse(BaseModel, Generic[T]):
    """全局统一接口响应体模型。"""

    code: int = Field(default=200, description="业务状态码（200-成功，其他-异常）")
    message: str = Field(default="操作成功", description="简体中文提示消息")
    data: T | None = Field(default=None, description="业务响应数据载荷")
    timestamp: str = Field(default_factory=current_timestamp_str, description="响应生成时间")


class PageData(BaseModel, Generic[T]):
    """统一分页响应数据结构。"""

    items: list[T] = Field(default_factory=list, description="当前页记录列表")
    total: int = Field(default=0, description="满足条件的总记录数")
    page: int = Field(default=1, description="当前页码（从1开始）")
    page_size: int = Field(default=20, description="每页条数")


def ok(data: Any = None, message: str = "操作成功") -> dict[str, Any]:
    """构造成功响应字典。"""
    return ApiResponse(code=200, message=message, data=data).model_dump()


def ok_page(
    items: list[Any],
    total: int,
    page: int = 1,
    page_size: int = 20,
    message: str = "查询成功",
) -> dict[str, Any]:
    """构造成功分页响应字典。"""
    payload = PageData(items=items, total=total, page=page, page_size=page_size)
    return ApiResponse(code=200, message=message, data=payload.model_dump()).model_dump()


def fail(code: int = 400, message: str = "请求处理失败", data: Any = None) -> dict[str, Any]:
    """构造失败响应字典。"""
    return ApiResponse(code=code, message=message, data=data).model_dump()
