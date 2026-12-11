"""Глобальные настройки платформы, которые владелец меняет в админ-панели.

Значения хранятся в platform_settings (ключ → JSON). Пока настройка одна — интервал
автосохранения совместных досок. Нет записи в БД — действует BOARD_AUTOSAVE_MINUTES
из окружения. Каждый процесс сервера перечитывает интервал раз в минуту, поэтому новое
значение применяется ко всем доскам без перезапуска.
"""
import json
from datetime import datetime, timezone

from core import BaseScenario, register_scenario
from pydantic import BaseModel, Field

from app.core.board_settings import AUTOSAVE_MAX_MINUTES, AUTOSAVE_MIN_MINUTES, board_settings
from app.utils.admin_audit import audit

BOARD_AUTOSAVE_KEY = 'board_autosave_minutes'


class AdminSettingsActorDTO(BaseModel):
    actor_id: int = Field(gt=0)
    ip: str | None = None


class BoardSettingsSaveDTO(AdminSettingsActorDTO):
    """autosave_minutes = None — вернуть значение по умолчанию из окружения."""
    autosave_minutes: int | None = Field(default=None, ge=AUTOSAVE_MIN_MINUTES, le=AUTOSAVE_MAX_MINUTES)


class AutosaveInterval(BaseModel):
    minutes: int


class BoardSettingsView(BaseModel):
    autosave_minutes: int
    default_minutes: int
    min_minutes: int = AUTOSAVE_MIN_MINUTES
    max_minutes: int = AUTOSAVE_MAX_MINUTES
    custom: bool
    updated_at: datetime | None = None


def _minutes(raw) -> int | None:
    try:
        value = int(json.loads(raw))
    except (TypeError, ValueError):
        return None
    return value if AUTOSAVE_MIN_MINUTES <= value <= AUTOSAVE_MAX_MINUTES else None


async def _autosave_row(db) -> dict | None:
    rows = await db.query('SELECT value, updated_at FROM platform_settings WHERE key = :k', {'k': BOARD_AUTOSAVE_KEY})
    return rows[0] if rows else None


async def _view(db) -> BoardSettingsView:
    row = await _autosave_row(db)
    custom = _minutes(row['value']) if row else None
    return BoardSettingsView(autosave_minutes=custom or board_settings.autosave_minutes,
                             default_minutes=board_settings.autosave_minutes, custom=custom is not None,
                             updated_at=row['updated_at'] if custom is not None else None)


@register_scenario('boards.autosave_interval', dto=None, response=AutosaveInterval)
class BoardAutosaveInterval(BaseScenario):
    """Действующий интервал автосохранения досок: настройка владельца или значение из окружения."""
    async def execute(self, dto):
        return AutosaveInterval(minutes=(await _view(self._db)).autosave_minutes)


@register_scenario('admin_board_settings', dto=AdminSettingsActorDTO, response=BoardSettingsView)
class AdminBoardSettings(BaseScenario):
    async def execute(self, dto):
        return await _view(self._db)


@register_scenario('admin_board_settings_save', dto=BoardSettingsSaveDTO, response=BoardSettingsView)
class AdminBoardSettingsSave(BaseScenario):
    """Задать интервал автосохранения для всех досок или вернуть значение по умолчанию."""
    async def execute(self, dto):
        before = await _view(self._db)
        if dto.autosave_minutes is None:
            await self._db.query('DELETE FROM platform_settings WHERE key = :k RETURNING key',
                                 {'k': BOARD_AUTOSAVE_KEY}, channel='write')
        else:
            await self._db.query(
                'INSERT INTO platform_settings (key, value, updated_at, updated_by) VALUES (:k, :v, :now, :by) '
                'ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at, '
                'updated_by = EXCLUDED.updated_by RETURNING key',
                {'k': BOARD_AUTOSAVE_KEY, 'v': json.dumps(dto.autosave_minutes), 'now': datetime.now(timezone.utc),
                 'by': dto.actor_id}, channel='write')
        after = await _view(self._db)
        await audit(self._db, dto.actor_id, 'board_settings_update', 'platform_settings:' + BOARD_AUTOSAVE_KEY,
                    {'from': before.autosave_minutes, 'to': after.autosave_minutes, 'custom': after.custom}, dto.ip)
        return after
