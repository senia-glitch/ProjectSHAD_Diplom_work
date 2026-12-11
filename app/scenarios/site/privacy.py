"""Политика обработки персональных данных (152-ФЗ): публичный текст и реквизиты оператора.

Текст — шаблон privacy_policy.md, реквизиты оператора и номер редакции владелец задаёт
в админ-панели (platform_settings, ключ privacy_policy). Новая редакция увеличивает номер:
пользователи, согласившиеся с прежней, подтверждают согласие заново при следующем входе.
"""
import json
from datetime import date, datetime, timezone
from pathlib import Path

from core import BaseScenario, register_scenario
from pydantic import BaseModel, Field, field_validator

from app.core import consent_gate
from app.utils.admin_audit import audit

PRIVACY_KEY = 'privacy_policy'
FIRST_EDITION = date(2026, 12, 11)
NOT_SET = '[не указано]'
TEMPLATE = (Path(__file__).with_name('privacy_policy.md')).read_text(encoding='utf-8')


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
    rows = await db.query('SELECT value FROM platform_settings WHERE key = :k', {'k': PRIVACY_KEY})
    data = {}
    if rows:
        try:
            data = json.loads(rows[0]['value']) or {}
        except (TypeError, ValueError):
            data = {}
    try:
        operator = Operator(**(data.get('operator') or {}))
    except ValueError:
        operator = Operator()
    try:
        version = max(1, int(data.get('version') or 1))
        edition = date.fromisoformat(data['edition_date']) if data.get('edition_date') else FIRST_EDITION
    except (TypeError, ValueError):
        version, edition = 1, FIRST_EDITION
    return PolicyState(version=version, edition_date=edition, operator=operator,
                       configured=bool(operator.name and operator.email))


def render_policy(state: PolicyState) -> str:
    values = {
        'operator_name': state.operator.name, 'operator_inn': state.operator.inn,
        'operator_address': state.operator.address, 'operator_email': state.operator.email,
        'version': str(state.version), 'updated': state.edition_date.strftime('%d.%m.%Y'),
    }
    text = TEMPLATE
    for key, value in values.items():
        text = text.replace('{{' + key + '}}', value or NOT_SET)
    return text


@register_scenario('site.privacy', dto=None, response=PrivacyPolicy)
class PublicPrivacyPolicy(BaseScenario):
    """Действующая редакция политики — для гостей и пользователей."""
    async def execute(self, dto):
        state = await current_policy(self._db)
        return PrivacyPolicy(**state.model_dump(), text=render_policy(state))


@register_scenario('admin_privacy_settings', dto=PrivacyActorDTO, response=PolicyState)
class AdminPrivacySettings(BaseScenario):
    async def execute(self, dto):
        return await current_policy(self._db)


@register_scenario('admin_privacy_settings_save', dto=PrivacySaveDTO, response=PolicyState)
class AdminPrivacySettingsSave(BaseScenario):
    """Реквизиты оператора; по желанию — новая редакция, требующая повторного согласия."""
    async def execute(self, dto):
        before = await current_policy(self._db)
        now = datetime.now(timezone.utc)
        version = before.version + 1 if dto.new_edition else before.version
        edition = now.date() if dto.new_edition else before.edition_date
        value = {'operator': dto.operator.model_dump(), 'version': version, 'edition_date': edition.isoformat()}
        await self._db.query(
            'INSERT INTO platform_settings (key, value, updated_at, updated_by) VALUES (:k, :v, :now, :by) '
            'ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at, '
            'updated_by = EXCLUDED.updated_by RETURNING key',
            {'k': PRIVACY_KEY, 'v': json.dumps(value, ensure_ascii=False), 'now': now, 'by': dto.actor_id},
            channel='write')
        await audit(self._db, dto.actor_id, 'privacy_policy_update', 'platform_settings:' + PRIVACY_KEY,
                    {'version': version, 'new_edition': dto.new_edition}, dto.ip)
        if dto.new_edition:
            consent_gate.forget_all()  # новая редакция требует согласия сразу, без ожидания TTL
        return await current_policy(self._db)
