from fastapi import status

from invoice_agent.api.errors import ApiError
from invoice_agent.storage.pagination import Cursor


def decode_cursor(token: str | None) -> Cursor | None:
    if not token:
        return None
    try:
        return Cursor.decode(token)
    except ValueError as error:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid_cursor", str(error)) from error
