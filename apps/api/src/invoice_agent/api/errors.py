from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from invoice_agent.accounts.errors import (
    AccountError,
    EmailTaken,
    InvalidCredentials,
    NotAuthenticated,
    TooManyAttempts,
)
from invoice_agent.chat.errors import ChatError, ChatLimitReached, ChatUnavailable
from invoice_agent.invoices.errors import (
    DemoLimitReached,
    DocumentError,
    DocumentNotApprovable,
    DocumentNotEditable,
    DocumentNotFound,
    FileTooLarge,
    NotAPdf,
    UploadLimitReached,
)

DOMAIN_ERRORS: dict[type[Exception], tuple[int, str]] = {
    NotAPdf: (status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "not_a_pdf"),
    FileTooLarge: (status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large"),
    DocumentNotFound: (status.HTTP_404_NOT_FOUND, "document_not_found"),
    DocumentNotEditable: (status.HTTP_409_CONFLICT, "document_not_editable"),
    DocumentNotApprovable: (status.HTTP_409_CONFLICT, "document_not_approvable"),
    UploadLimitReached: (status.HTTP_429_TOO_MANY_REQUESTS, "upload_limit_reached"),
    DemoLimitReached: (status.HTTP_429_TOO_MANY_REQUESTS, "demo_limit_reached"),
    NotAuthenticated: (status.HTTP_401_UNAUTHORIZED, "not_authenticated"),
    InvalidCredentials: (status.HTTP_401_UNAUTHORIZED, "invalid_credentials"),
    EmailTaken: (status.HTTP_409_CONFLICT, "email_taken"),
    TooManyAttempts: (status.HTTP_429_TOO_MANY_REQUESTS, "too_many_attempts"),
    ChatLimitReached: (status.HTTP_429_TOO_MANY_REQUESTS, "chat_limit_reached"),
    ChatUnavailable: (status.HTTP_503_SERVICE_UNAVAILABLE, "chat_unavailable"),
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


def describe(error: Exception) -> tuple[int, str]:
    for error_type, description in DOMAIN_ERRORS.items():
        if isinstance(error, error_type):
            return description
    return status.HTTP_400_BAD_REQUEST, "invalid_request"


async def handle_domain_error(_: Request, error: Exception) -> JSONResponse:
    status_code, code = describe(error)
    return error_response(status_code, code, str(error))


async def handle_api_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ApiError)
    return error_response(error.status_code, error.code, str(error))


async def handle_validation_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    problems = "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors())
    return error_response(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_request", problems)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DocumentError, handle_domain_error)
    app.add_exception_handler(AccountError, handle_domain_error)
    app.add_exception_handler(ChatError, handle_domain_error)
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
