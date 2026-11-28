from collections.abc import Awaitable, Callable, Collection

from fastapi import FastAPI, Request, Response, status

from invoice_agent.api.errors import error_response

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

type CallNext = Callable[[Request], Awaitable[Response]]


def guard_origins(app: FastAPI, allowed: Collection[str]) -> None:
    @app.middleware("http")
    async def check_origin(request: Request, call_next: CallNext) -> Response:
        origin = request.headers.get("origin")
        if request.method in UNSAFE_METHODS and origin is not None and origin not in allowed:
            return error_response(
                status.HTTP_403_FORBIDDEN, "forbidden_origin", f"requests from {origin} are not accepted"
            )
        return await call_next(request)
