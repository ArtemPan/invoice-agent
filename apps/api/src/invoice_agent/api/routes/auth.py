from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status

from invoice_agent.api.cookies import SESSION_COOKIE, clear_session_cookie, set_session_cookie
from invoice_agent.api.dependencies import (
    AccountServiceDep,
    CurrentUserDep,
    DocumentServiceDep,
    OptionalUserDep,
    SettingsDep,
)
from invoice_agent.api.schemas import AllowanceOut, MeOut, RegistrationIn, SignInIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/guest", status_code=status.HTTP_201_CREATED)
async def start_guest(response: Response, accounts: AccountServiceDep, settings: SettingsDep) -> UserOut:
    signed_in = await accounts.start_guest()
    set_session_cookie(response, signed_in, secure=settings.cookie_secure)
    return UserOut.from_user(signed_in.user)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegistrationIn,
    response: Response,
    accounts: AccountServiceDep,
    settings: SettingsDep,
    current: OptionalUserDep,
) -> UserOut:
    signed_in = await accounts.register(body.email, body.password, current)
    set_session_cookie(response, signed_in, secure=settings.cookie_secure)
    return UserOut.from_user(signed_in.user)


@router.post("/login")
async def sign_in(body: SignInIn, response: Response, accounts: AccountServiceDep, settings: SettingsDep) -> UserOut:
    signed_in = await accounts.sign_in(body.email, body.password)
    set_session_cookie(response, signed_in, secure=settings.cookie_secure)
    return UserOut.from_user(signed_in.user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out(
    response: Response,
    accounts: AccountServiceDep,
    settings: SettingsDep,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE, include_in_schema=False)] = None,
) -> None:
    if token:
        await accounts.sign_out(token)
    clear_session_cookie(response, secure=settings.cookie_secure)


@router.get("/me")
async def me(user: CurrentUserDep, documents: DocumentServiceDep) -> MeOut:
    return MeOut(user=UserOut.from_user(user), uploads=AllowanceOut.from_allowance(await documents.allowance()))
