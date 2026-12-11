"""Серверное требование согласия на обработку персональных данных (152-ФЗ).

Ученик и репетитор без согласия с действующей редакцией политики не выполняют
действий с данными: HTTP отвечает 403 с кодом CONSENT_REQUIRED_CODE, WebSocket
закрывается. Открыты только действия, без которых нельзя прочитать политику, дать
согласие, выгрузить свои данные или удалить аккаунт (отозвать согласие), а также
вход, выход, смена пароля и служебные маршруты.

Подтверждённое согласие запоминается в памяти процесса на CONFIRMED_TTL секунд
(приложение работает одним процессом, см. app/core/blocklist.py); отсутствие
согласия не запоминается — принятое согласие действует со следующего запроса.
Выпуск новой редакции сбрасывает память сразу (forget_all), правка таблиц
вручную через админку БД — тоже.
"""
import logging
import time

from core import CoreError

from app.core.exceptions import ForbiddenError

logger = logging.getLogger(__name__)

CONSENT_ROLES = frozenset({"student", "tutor"})
CONSENT_REQUIRED_CODE = 4033
CONFIRMED_TTL = 60.0

# Действия, доступные без согласия с действующей редакцией.
EXEMPT_ACTIONS = frozenset({
    "auth.admin_key_login", "auth.login", "auth.logout", "auth.refresh",
    "service.docs", "service.health", "service.openapi", "service.ready", "service.redoc",
    "site.blocks", "site.privacy", "system.server_time", "logs.write_logs",
    "users.register_user", "users.get_me", "users.change_password",
    "users.consent_status", "users.consent_accept", "users.export_me", "users.delete_me",
})

_confirmed: dict[int, float] = {}


class ConsentRequiredError(ForbiddenError):
    default_code = CONSENT_REQUIRED_CODE

    def __init__(self, message: str = ("Нужно согласие с действующей редакцией политики "
                                       "обработки персональных данных")):
        super().__init__(message, code=CONSENT_REQUIRED_CODE)


class ConsentCheckUnavailableError(CoreError):
    def __init__(self, message: str = "Не удалось проверить согласие на обработку данных, повторите позже"):
        super().__init__(message, code=3503, http_status=503)


def needs_check(principal: dict, action: str | None) -> bool:
    return principal.get("role") in CONSENT_ROLES and action not in EXEMPT_ACTIONS


def remember(user_id: int) -> None:
    _confirmed[int(user_id)] = time.monotonic() + CONFIRMED_TTL


def forget(user_id: int) -> None:
    _confirmed.pop(int(user_id), None)


def forget_all() -> None:
    _confirmed.clear()


def _is_confirmed(user_id: int) -> bool:
    expires = _confirmed.get(user_id)
    if expires is None:
        return False
    if expires <= time.monotonic():
        _confirmed.pop(user_id, None)
        return False
    return True


async def ensure(principal: dict, action: str | None) -> None:
    """Пропускает действие или бросает ConsentRequiredError (403)."""
    if not needs_check(principal, action):
        return
    user_id = principal["user_id"]
    if _is_confirmed(user_id):
        return
    from core import run
    from app.scenarios.users.privacy import MeDTO
    try:
        status = await run("users.consent_status", MeDTO(me_id=user_id, role=principal["role"]))
    except Exception:
        logger.exception("consent check failed for user %s", user_id)
        raise ConsentCheckUnavailableError() from None
    if status.required:
        raise ConsentRequiredError()
    remember(user_id)
