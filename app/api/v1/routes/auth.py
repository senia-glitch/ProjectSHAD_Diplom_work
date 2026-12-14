from core import CoreError, ValidationError, run
from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from app.api.access import external_scenario
from app.scenarios.auth.login import LoginDTO, LoginResponse
from app.scenarios.auth.logout import LogoutDTO, LogoutResponse
from app.scenarios.auth.refresh import RefreshDTO, RefreshResponse
from app.scenarios.admin.panel import AdminKeyLoginDTO, AdminKeyLoginResponse
from app.core import mailer
from app.core.auth_guard import login_guard, recovery_limit, reset_confirm_limit
from app.scenarios.users.password_reset import (ConfirmResetDTO, PasswordChanged, RequestResetDTO,
                                                ResetRequested)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
@external_scenario("auth.login", core="login")
async def login(request: Request, dto: LoginDTO):
    ip = request.client.host if request.client else "unknown"
    login_guard.check(ip, dto.username)
    try:
        result = await run("login", dto)
    except ValidationError:  # неверный логин или пароль; заблокированная запись — не перебор
        login_guard.failed(ip, dto.username)
        raise
    login_guard.succeeded(ip, dto.username)
    return result


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


class PasswordResetInfo(BaseModel):
    available: bool


class ResetRequestBody(BaseModel):
    login: str = Field(min_length=1, max_length=255)


@router.get("/password-reset", response_model=PasswordResetInfo)
@external_scenario("auth.password_reset_info")
async def password_reset_info():
    """Можно ли восстановить пароль по почте (на сервере настроены адрес сайта и отправка писем)."""
    return PasswordResetInfo(available=mailer.settings().enabled)


@router.post("/password-reset/request", response_model=ResetRequested)
@external_scenario("auth.password_reset_request", core="request_password_reset")
async def password_reset_request(request: Request, body: ResetRequestBody):
    if not mailer.settings().enabled:
        raise CoreError("Восстановление пароля по почте не настроено", http_status=503)
    recovery_limit.hit(_ip(request))
    return await run("request_password_reset", RequestResetDTO(login=body.login, ip=_ip(request)))


@router.post("/password-reset/confirm", response_model=PasswordChanged)
@external_scenario("auth.password_reset_confirm", core="confirm_password_reset")
async def password_reset_confirm(request: Request, dto: ConfirmResetDTO):
    reset_confirm_limit.hit(_ip(request))
    return await run("confirm_password_reset", dto)


@router.post("/refresh", response_model=RefreshResponse)
@external_scenario("auth.refresh", core="refresh")
async def refresh(dto: RefreshDTO):
    return await run("refresh", dto)


@router.post("/logout", response_model=LogoutResponse)
@external_scenario("auth.logout", core="logout")
async def logout(dto: LogoutDTO):
    return await run("logout", dto)



class AdminKeyBody(BaseModel):
    key: str = Field(min_length=10, max_length=200)


@router.post("/admin-key", response_model=AdminKeyLoginResponse)
@external_scenario("auth.admin_key_login", core="admin_key_login")
async def admin_key_login(request: Request, body: AdminKeyBody):
    """Вход владельца по уникальному ключу (страница /admin/login)."""
    ip = request.client.host if request.client else None
    return await run("admin_key_login", AdminKeyLoginDTO(key=body.key, ip=ip))
