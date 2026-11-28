from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from invoice_agent.invoices.errors import DocumentError, DocumentNotFound, FileTooLarge, NotAPdf

DOCUMENT_ERRORS: dict[type[DocumentError], tuple[int, str]] = {
    NotAPdf: (status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "not_a_pdf"),
    FileTooLarge: (status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large"),
    DocumentNotFound: (status.HTTP_404_NOT_FOUND, "document_not_found"),
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


def describe(error: Exception) -> tuple[int, str]:
    for error_type, description in DOCUMENT_ERRORS.items():
        if isinstance(error, error_type):
            return description
    return status.HTTP_400_BAD_REQUEST, "invalid_document"


async def handle_document_error(_: Request, error: Exception) -> JSONResponse:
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
    app.add_exception_handler(DocumentError, handle_document_error)
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
