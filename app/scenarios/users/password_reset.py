"""Восстановление пароля по почте.

Запрос: по логину или почте находим учётную запись и отправляем на её почту одноразовую ссылку (час).
Ответ всегда одинаковый — по нему нельзя узнать, есть ли такая учётная запись. Администратору,
заблокированным записям и после трёх запросов за час письмо не отправляется.
Смена: токен из ссылки (в базе — только его хеш) меняет пароль, закрывает все сеансы и гасит
остальные ссылки этой записи.
"""
import asyncio
import hashlib
import secrets

from core import BaseScenario, ValidationError, register_scenario, tracked_scenario
from core.utils.security import hash_password
from pydantic import BaseModel, Field

from app.core import mailer
from app.core.auth_guard import login_guard
from app.core.exceptions import ForbiddenError
from app.utils.validation import PasswordStr

RESET_HOURS = 1
REQUESTS_PER_HOUR = 3
INVALID_LINK = 'Ссылка недействительна или устарела. Запросите восстановление пароля ещё раз'

# Письма уходят в фоне: ответ не ждёт SMTP, и по времени ответа не видно, нашлась ли запись.
_pending: set[asyncio.Task] = set()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def reset_letter(full_name: str, link: str) -> str:
    parts = (full_name or '').split()
    name = parts[1] if len(parts) >= 2 else (parts[0] if parts else '')
    greeting = f'Здравствуйте, {name}!' if name else 'Здравствуйте!'
    return (f'{greeting}\n\n'
            'Для вашей учётной записи SHAD запросили восстановление пароля.\n'
            f'Чтобы задать новый пароль, откройте ссылку (она действует {RESET_HOURS} час и только один раз):\n\n'
            f'{link}\n\n'
            'Если вы не запрашивали восстановление, просто проигнорируйте письмо: пароль не изменится.\n\n'
            '— SHAD\n')


class RequestResetDTO(BaseModel):
    login: str = Field(min_length=1, max_length=255)
    ip: str | None = Field(default=None, max_length=64)


class ResetRequested(BaseModel):
    ok: bool = True


class ConfirmResetDTO(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: PasswordStr


class PasswordChanged(BaseModel):
    ok: bool = True


@register_scenario('request_password_reset', dto=RequestResetDTO, response=ResetRequested)
@tracked_scenario('request_password_reset')
class RequestPasswordReset(BaseScenario):
    async def execute(self, dto: RequestResetDTO) -> ResetRequested:
        cfg = mailer.settings()
        if not cfg.enabled:
            return ResetRequested()
        login = dto.login.strip()
        rows = await self._db.query(
            'SELECT u.id, u.email, u.full_name, u.blocked_at, '
            '(EXISTS (SELECT 1 FROM "admins" a WHERE a.user_id = u.id)) AS is_admin '
            'FROM "users" u WHERE u.username = :login OR lower(u.email) = lower(:login) ORDER BY u.id LIMIT 1',
            {'login': login})
        user = rows[0] if rows else None
        if not user or user.get('blocked_at') or user.get('is_admin') or not user.get('email'):
            return ResetRequested()
        await self._db.query("DELETE FROM password_resets WHERE expires_at < now() - interval '30 days'",
                             {}, channel='write')
        recent = await self._db.query(
            "SELECT count(*) AS n FROM password_resets WHERE user_id = :uid AND created_at > now() - interval '1 hour'",
            {'uid': user['id']})
        if recent and recent[0]['n'] >= REQUESTS_PER_HOUR:
            return ResetRequested()
        token = secrets.token_urlsafe(32)
        await self._db.query(
            'INSERT INTO password_resets (user_id, token_hash, expires_at, ip) '
            f"VALUES (:uid, :hash, now() + interval '{RESET_HOURS} hour', :ip)",
            {'uid': user['id'], 'hash': token_hash(token), 'ip': dto.ip}, channel='write')
        # Токен — во фрагменте адреса (#): он не уходит на сервер и не попадает в журналы и Referer.
        link = f'{cfg.public_url}/reset-password#token={token}'
        task = asyncio.create_task(mailer.send_mail(user['email'], 'Восстановление пароля SHAD',
                                                    reset_letter(user.get('full_name'), link), cfg))
        _pending.add(task)
        task.add_done_callback(_pending.discard)
        return ResetRequested()


@register_scenario('confirm_password_reset', dto=ConfirmResetDTO, response=PasswordChanged)
@tracked_scenario('confirm_password_reset')
class ConfirmPasswordReset(BaseScenario):
    async def execute(self, dto: ConfirmResetDTO) -> PasswordChanged:
        rows = await self._db.query(
            'SELECT pr.id, pr.user_id, u.username, u.blocked_at FROM password_resets pr '
            'JOIN "users" u ON u.id = pr.user_id '
            'WHERE pr.token_hash = :hash AND pr.used_at IS NULL AND pr.expires_at > now()',
            {'hash': token_hash(dto.token)})
        if not rows:
            raise ValidationError(INVALID_LINK)
        row = rows[0]
        if row.get('blocked_at'):
            raise ForbiddenError('Учётная запись заблокирована')
        # Ссылка одноразовая: из двух одновременных запросов пароль сменит только один.
        claimed = await self._db.query(
            'UPDATE password_resets SET used_at = now() WHERE id = :id AND used_at IS NULL RETURNING id',
            {'id': row['id']}, channel='write')
        if not claimed:
            raise ValidationError(INVALID_LINK)
        new_hash = await hash_password(dto.new_password)
        await self._db.query('UPDATE "users" SET password_hash = :h, refresh_token = NULL WHERE id = :uid',
                             {'h': new_hash, 'uid': row['user_id']}, channel='write')
        await self._db.query('UPDATE password_resets SET used_at = now() WHERE user_id = :uid AND used_at IS NULL',
                             {'uid': row['user_id']}, channel='write')
        # Новый пароль задан владельцем почты: паузу за чужие неудачные попытки входа снимаем.
        login_guard.user.reset(row['username'].strip().lower())
        return PasswordChanged()
