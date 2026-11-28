from fastapi import Response

from invoice_agent.accounts.service import SignedIn

SESSION_COOKIE = "session"


def set_session_cookie(response: Response, signed_in: SignedIn, *, secure: bool) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        signed_in.token,
        expires=signed_in.expires_at,
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response, *, secure: bool) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", secure=secure, httponly=True, samesite="lax")
