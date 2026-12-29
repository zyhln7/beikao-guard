"""
全局自定义业务异常与 FastAPI 异常处理注册模块。

确保业务错误、参数校验错误、HTTP 异常与未捕获系统异常均以统一的
简体中文 `{code, message, data, timestamp}` JSON 格式返回前端，
同时避免在生产环境泄露底层堆栈敏感信息。
"""

import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.response import fail

logger = logging.getLogger(__name__)


class BusinessException(Exception):
    """通用业务异常类，用于在服务层主动中断并返回明确中文错误提示。"""

    def __init__(
        self,
        message: str = "业务处理失败",
        code: int = status.HTTP_400_BAD_REQUEST,
        data: object = None,
    ) -> None:
        self.message = message
        self.code = code
        self.data = data
        super().__init__(message)


# 常见 Pydantic 校验错误类型到简体中文说明的映射
_VALIDATION_ERROR_MAP: dict[str, str] = {
    "missing": "缺少必填字段",
    "string_type": "必须为字符串类型",
    "int_type": "必须为整数类型",
    "int_parsing": "无法解析为有效整数",
    "string_too_short": "字符长度不足",
    "string_too_long": "字符长度超出限制",
    "greater_than_equal": "数值低于允许下限",
    "less_than_equal": "数值超出允许上限",
    "value_error": "字段取值不合法",
}


def register_exception_handlers(app: FastAPI) -> None:
    """为 FastAPI 应用统一挂载全部全局异常处理器。"""

    @app.exception_handler(BusinessException)
    async def business_exception_handler(_: Request, exc: BusinessException) -> JSONResponse:
        """处理主动抛出的业务异常。"""
        http_status = exc.code if 100 <= exc.code < 600 else status.HTTP_400_BAD_REQUEST
        return JSONResponse(
            status_code=http_status,
            content=fail(code=exc.code, message=exc.message, data=exc.data),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        """处理 FastAPI/Starlette 标准 HTTP 异常并转为统一响应格式。"""
        detail = exc.detail if isinstance(exc.detail, str) else "请求失败，请检查参数或权限"
        return JSONResponse(
            status_code=exc.status_code,
            content=fail(code=exc.status_code, message=detail),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        """将请求参数校验错误格式化为易读的简体中文说明。"""
        errors = []
        for item in exc.errors():
            field_path = ".".join(str(loc) for loc in item.get("loc", []) if loc != "body")
            err_type = item.get("type", "")
            reason = _VALIDATION_ERROR_MAP.get(err_type, item.get("msg", "参数格式错误"))
            errors.append({"field": field_path or "参数", "reason": reason})

        first_msg = (
            f"参数校验失败：{errors[0]['field']} {errors[0]['reason']}"
            if errors
            else "请求参数格式不正确"
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=fail(code=422, message=first_msg, data={"errors": errors}),
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        """捕获数据库执行异常，记录日志并返回安全的中文提示。"""
        logger.exception("数据库操作异常 | 路径=%s | 详情=%s", request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=fail(code=500, message="数据库服务暂时不可用，请检查数据库连接与初始化配置"),
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """兜底捕获所有未预期异常，防止敏感堆栈泄露至前端。"""
        logger.exception("未捕获系统异常 | 路径=%s | 详情=%s", request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=fail(code=500, message="服务器内部繁忙，请稍后重试"),
        )
