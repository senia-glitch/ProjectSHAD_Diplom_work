# Глобальная настройка владельца: интервал автосохранения совместных досок.
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from pydantic import ValidationError

from app.core.board_settings import board_settings
from app.realtime.hub import Hub
from app.scenarios.admin.settings import (BOARD_AUTOSAVE_KEY, AdminBoardSettings, AdminBoardSettingsSave,
                                          AdminSettingsActorDTO, BoardAutosaveInterval, BoardSettingsSaveDTO)


class DummyMetrics:
    def __getattr__(self, name):
        return lambda *a, **k: None


class StubDB:
    """platform_settings в памяти и журнал действий владельца."""
    def __init__(self, stored=None):
        self.rows = {}
        if stored is not None:
            self.rows[BOARD_AUTOSAVE_KEY] = {'value': stored, 'updated_at': '2026-12-11T10:00:00+00:00'}
        self.audit = []

    async def query(self, sql, params, **kw):
        if sql.startswith('SELECT value, updated_at FROM platform_settings'):
            row = self.rows.get(params['k'])
            return [row] if row else []
        if sql.startswith('INSERT INTO platform_settings'):
            self.rows[params['k']] = {'value': params['v'], 'updated_at': params['now'], 'by': params['by']}
            return [{'key': params['k']}]
        if sql.startswith('DELETE FROM platform_settings'):
            return [{'key': params['k']}] if self.rows.pop(params['k'], None) else []
        raise AssertionError(sql)

    async def create(self, table, data):
        assert table == 'admin_audit'
        self.audit.append(data)
        return data


def run(coro):
    return asyncio.run(coro)


def scenario(cls, db):
    return cls(db=db, metrics=DummyMetrics())


def test_default_interval_comes_from_environment():
    db = StubDB()
    view = run(scenario(AdminBoardSettings, db).execute(AdminSettingsActorDTO(actor_id=1)))
    assert view.autosave_minutes == board_settings.autosave_minutes == view.default_minutes
    assert view.custom is False and view.updated_at is None
    assert run(scenario(BoardAutosaveInterval, db).execute(None)).minutes == board_settings.autosave_minutes


def test_owner_sets_and_resets_interval_with_audit():
    db = StubDB()
    saved = run(scenario(AdminBoardSettingsSave, db).execute(
        BoardSettingsSaveDTO(actor_id=7, ip='127.0.0.1', autosave_minutes=5)))
    assert saved.autosave_minutes == 5 and saved.custom is True and saved.updated_at is not None
    assert json.loads(db.rows[BOARD_AUTOSAVE_KEY]['value']) == 5 and db.rows[BOARD_AUTOSAVE_KEY]['by'] == 7
    assert run(scenario(BoardAutosaveInterval, db).execute(None)).minutes == 5
    assert db.audit[-1]['action'] == 'board_settings_update'
    assert json.loads(db.audit[-1]['details']) == {'from': board_settings.autosave_minutes, 'to': 5, 'custom': True}

    reset = run(scenario(AdminBoardSettingsSave, db).execute(BoardSettingsSaveDTO(actor_id=7)))
    assert reset.custom is False and reset.autosave_minutes == board_settings.autosave_minutes
    assert BOARD_AUTOSAVE_KEY not in db.rows and len(db.audit) == 2


def test_broken_stored_value_falls_back_to_default():
    for stored in ('"abc"', '0', '99999', 'not json'):
        view = run(scenario(AdminBoardSettings, StubDB(stored)).execute(AdminSettingsActorDTO(actor_id=1)))
        assert view.autosave_minutes == board_settings.autosave_minutes and view.custom is False


@pytest.mark.parametrize('minutes', [0, -1, 1441])
def test_interval_bounds(minutes):
    with pytest.raises(ValidationError):
        BoardSettingsSaveDTO(actor_id=1, autosave_minutes=minutes)


def test_autosave_loop_rereads_interval_and_keeps_last_on_error():
    values = [300.0, 60.0, RuntimeError('db down')]

    async def source():
        value = values.pop(0) if values else 60.0
        if isinstance(value, Exception):
            raise value
        return value

    async def main():
        hub = Hub()
        task = asyncio.create_task(hub.autosave_loop(120, check_seconds=0.01, interval_source=source,
                                                     refresh_seconds=0))
        await asyncio.sleep(0)
        assert hub.autosave_seconds == 300.0  # первое чтение — до первого ожидания
        while values:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.03)
        task.cancel()
        return hub.autosave_seconds

    assert run(main()) == 60.0  # ошибка чтения не сбрасывает интервал


# ---------- сквозной сценарий на PostgreSQL (отдельная TEST_DB_URL) ----------

@pytest.mark.integration
@pytest.mark.skipif(__import__('os').getenv('SHAD_RUN_DB_TESTS') != '1', reason='Set SHAD_RUN_DB_TESTS=1')
def test_board_settings_on_postgresql(monkeypatch, tmp_path, configure_test_operator):
    import asyncio as aio
    import secrets

    from sqlalchemy import create_engine, text

    from scripts.db_config import select_database
    from scripts.migrate import migrate
    for name in ('DB_URL', 'DB_URL_ASYNC'):
        monkeypatch.delenv(name, raising=False)
    url = select_database(test=True)
    migrate()
    configure_test_operator(url)
    from core.scenario_registry import ScenarioRegistry
    from core.utils.security import hash_password
    from fastapi.testclient import TestClient

    from app.main import app
    from app.realtime.hub import hub
    from app.utils import frontend_log
    from app.utils.admin_audit import hash_admin_key, new_admin_key
    monkeypatch.setattr(ScenarioRegistry, '_scenarios', dict(ScenarioRegistry._scenarios))
    monkeypatch.setattr(frontend_log, 'LOG_FILE', tmp_path / 'frontend.log')
    monkeypatch.setattr(hub, 'autosave_seconds', hub.autosave_seconds)
    suffix, key = secrets.token_hex(5), new_admin_key()
    engine = create_engine(url, hide_parameters=True)
    admin_id = None

    with TestClient(app, raise_server_exceptions=False) as client:
        def request(method, path, token=None, body=None, status=200):
            headers = {'Authorization': 'Bearer ' + token} if token else {}
            response = client.request(method, '/api/v1' + path, headers=headers, json=body)
            assert response.status_code == status, (method, path, response.status_code, response.text)
            return response.json() if response.content else None

        tutor = request('POST', '/users/register', body={'pd_consent': True, 
            'role': 'tutor', 'username': f'set_{suffix}', 'password': secrets.token_hex(12),
            'full_name': 'Настройки Репетитор', 'email': f'set_{suffix}@example.test'})
        try:
            with engine.begin() as db:
                db.execute(text('DELETE FROM platform_settings WHERE key = :k'), {'k': BOARD_AUTOSAVE_KEY})
                role = db.execute(text("SELECT id FROM roles WHERE name = 'admin'")).scalar_one()
                admin_id = db.execute(text(
                    'INSERT INTO users (role_id, username, personal_number, password_hash, full_name, email, created_at) '
                    'VALUES (:r, :u, :pn, :ph, :n, :e, now()) RETURNING id'),
                    {'r': role, 'u': f'adm_{suffix}', 'pn': suffix, 'n': 'Настройки Владелец',
                     'ph': aio.run(hash_password(secrets.token_urlsafe(16))), 'e': f'adm_{suffix}@example.test'}
                ).scalar_one()
                db.execute(text('INSERT INTO admins (user_id, key_hash, key_created_at) VALUES (:id, :h, now())'),
                           {'id': admin_id, 'h': hash_admin_key(key)})
            admin = request('POST', '/auth/admin-key', body={'key': key})['access_token']

            # Только владелец видит и меняет настройку.
            request('GET', '/admin/settings/boards', tutor['access_token'], status=403)
            request('PUT', '/admin/settings/boards', tutor['access_token'], {'autosave_minutes': 3}, status=403)
            view = request('GET', '/admin/settings/boards', admin)
            assert view['custom'] is False and view['autosave_minutes'] == board_settings.autosave_minutes
            request('PUT', '/admin/settings/boards', admin, {'autosave_minutes': 0}, status=422)
            request('PUT', '/admin/settings/boards', admin, {'autosave_minutes': 1441}, status=422)

            saved = request('PUT', '/admin/settings/boards', admin, {'autosave_minutes': 7})
            assert saved['custom'] is True and saved['autosave_minutes'] == 7 and saved['updated_at']
            assert hub.autosave_seconds == 7 * 60  # процесс применил интервал сразу
            assert request('GET', '/admin/settings/boards', admin)['autosave_minutes'] == 7
            actions = [a['action'] for a in request('GET', '/admin/audit?action=board_settings_update', admin)['items']]
            assert actions and set(actions) == {'board_settings_update'}

            reset = request('PUT', '/admin/settings/boards', admin, {'autosave_minutes': None})
            assert reset['custom'] is False and reset['autosave_minutes'] == board_settings.autosave_minutes
        finally:
            with engine.begin() as db:
                db.execute(text('DELETE FROM platform_settings WHERE key = :k'), {'k': BOARD_AUTOSAVE_KEY})
                if admin_id:
                    db.execute(text('DELETE FROM admin_audit WHERE admin_user_id = :id'), {'id': admin_id})
                    db.execute(text('DELETE FROM admins WHERE user_id = :id'), {'id': admin_id})
                    db.execute(text('DELETE FROM users WHERE id = :id'), {'id': admin_id})
            engine.dispose()
            client.post('/api/v1/users/me/delete', headers={'Authorization': 'Bearer ' + tutor['access_token']}, json={})
