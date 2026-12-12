"""Политика обработки персональных данных (152-ФЗ): публичный текст и реквизиты оператора.

Текст — шаблон privacy_policy.md, реквизиты оператора и номер редакции владелец задаёт
в админ-панели (platform_settings, ключ privacy_policy). Новая редакция увеличивает номер:
пользователи, согласившиеся с прежней, подтверждают согласие заново при следующем входе.
"""
import json
from datetime import date, datetime, timezone
from pathlib import Path
import re

from core import BaseScenario, ConflictError, ValidationError, register_scenario
from pydantic import BaseModel, Field, field_validator

from app.core import consent_gate
from app.utils.admin_audit import audit

PRIVACY_KEY = 'privacy_policy'
FIRST_EDITION = date(2026, 12, 11)
NOT_SET = '[не указано]'
TEMPLATE = (Path(__file__).with_name('privacy_policy.md')).read_text(encoding='utf-8')
REGISTRATION_UNAVAILABLE = 'Регистрация временно недоступна: оператор ещё не опубликовал реквизиты.'


def _clean(value):
    return ' '.join(str(value or '').split())


class Operator(BaseModel):
    name: str = Field(default='', max_length=300)
    inn: str = Field(default='', max_length=100)
    address: str = Field(default='', max_length=500)
    email: str = Field(default='', max_length=255, pattern=r'^$|^[^@\s]+@[^@\s]+\.[^@\s]+$')

    @field_validator('name', 'inn', 'address', 'email', mode='before')
    @classmethod
    def _strip(cls, value):
        return _clean(value)

    @property
    def configured(self) -> bool:
        return bool(self.name and self.email)


class PolicyState(BaseModel):
    version: int
    edition_date: date
    operator: Operator
    configured: bool  # владелец указал наименование оператора и почту для обращений


class PrivacyPolicy(PolicyState):
    text: str


class PrivacyActorDTO(BaseModel):
    actor_id: int = Field(gt=0)
    ip: str | None = None


class PrivacySaveDTO(PrivacyActorDTO):
    operator: Operator
    new_edition: bool = False  # выпустить новую редакцию: всем подтвердить согласие заново


async def current_policy(db) -> PolicyState:
    return _policy_state(_policy_document(await _stored_policy(db)))


async def _stored_policy(db) -> str | None:
    rows = await db.query('SELECT value FROM platform_settings WHERE key = :k', {'k': PRIVACY_KEY})
    return rows[0]['value'] if rows else None


def _policy_document(value: str | None) -> dict:
    try:
        data = json.loads(value) if value else {}
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _policy_state(data: dict) -> PolicyState:
    try:
        operator = Operator(**(data.get('operator') or {}))
    except (TypeError, ValueError):
        operator = Operator()
    try:
        version = max(1, int(data.get('version') or 1))
        edition = date.fromisoformat(data['edition_date']) if data.get('edition_date') else FIRST_EDITION
    except (TypeError, ValueError):
        version, edition = 1, FIRST_EDITION
    return PolicyState(version=version, edition_date=edition, operator=operator,
                       configured=operator.configured)


def render_policy(state: PolicyState) -> str:
    values = {
        'operator_name': state.operator.name, 'operator_inn': state.operator.inn,
        'operator_address': state.operator.address, 'operator_email': state.operator.email,
        'version': str(state.version), 'updated': state.edition_date.strftime('%d.%m.%Y'),
    }
    return re.sub(r'\{\{(\w+)\}\}', lambda match: values[match[1]] or NOT_SET, TEMPLATE)


async def published_policy(db) -> PrivacyPolicy:
    data = _policy_document(await _stored_policy(db))
    state = _policy_state(data)
    text = data.get('text')
    return PrivacyPolicy(**state.model_dump(), text=text if isinstance(text, str) and text else render_policy(state))


@register_scenario('site.privacy', dto=None, response=PrivacyPolicy)
class PublicPrivacyPolicy(BaseScenario):
    """Действующая редакция политики — для гостей и пользователей."""
    async def execute(self, dto):
        return await published_policy(self._db)


@register_scenario('admin_privacy_settings', dto=PrivacyActorDTO, response=PolicyState)
class AdminPrivacySettings(BaseScenario):
    async def execute(self, dto):
        return await current_policy(self._db)


@register_scenario('admin_privacy_settings_save', dto=PrivacySaveDTO, response=PolicyState)
class AdminPrivacySettingsSave(BaseScenario):
    """Изменение опубликованного текста всегда получает новый номер редакции."""
    async def execute(self, dto):
        previous = await _stored_policy(self._db)
        before = _policy_state(_policy_document(previous))
        if not dto.operator.configured:
            raise ValidationError('Укажите наименование оператора и почту для обращений')
        if not dto.new_edition and dto.operator == before.operator:
            return before
        now = datetime.now(timezone.utc)
        edition = PolicyState(version=before.version + 1, edition_date=now.date(), operator=dto.operator, configured=True)
        value = {**edition.model_dump(mode='json', exclude={'configured'}), 'text': render_policy(edition)}
        saved = await self._db.query(
            'INSERT INTO platform_settings (key, value, updated_at, updated_by) VALUES (:k, :v, :now, :by) '
            'ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at, '
            'updated_by = EXCLUDED.updated_by WHERE platform_settings.value = CAST(:previous AS text) RETURNING key',
            {'k': PRIVACY_KEY, 'v': json.dumps(value, ensure_ascii=False), 'now': now, 'by': dto.actor_id,
             'previous': previous},
            channel='write')
        if not saved:
            raise ConflictError('Политика уже изменилась. Обновите страницу и повторите сохранение.')
        consent_gate.forget_all()
        await audit(self._db, dto.actor_id, 'privacy_policy_update', 'platform_settings:' + PRIVACY_KEY,
                    {'version': edition.version, 'new_edition': True}, dto.ip)
        return edition
