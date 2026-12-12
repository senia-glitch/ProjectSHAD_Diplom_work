# 152-ФЗ: политика обработки ПД, согласие при регистрации и при новой редакции, выгрузка данных.
import asyncio
import json
import os
import secrets
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from pydantic import ValidationError

from app.scenarios.site.privacy import (FIRST_EDITION, NOT_SET, PRIVACY_KEY, Operator, current_policy,
                                        render_policy)


class SettingsDB:
    def __init__(self, value=None):
        self.value = value

    async def query(self, sql, params, **kw):
        assert sql.startswith('SELECT value FROM platform_settings') and params['k'] == PRIVACY_KEY
        return [{'value': self.value}] if self.value is not None else []


def policy(value=None):
    return asyncio.run(current_policy(SettingsDB(value)))


def test_default_policy_is_first_edition_without_operator():
    state = policy()
    assert state.version == 1 and state.edition_date == FIRST_EDITION and state.configured is False
    text = render_policy(state)
    assert '{{' not in text and NOT_SET in text and 'Редакция № 1 от 11.12.2026' in text
    assert '152-ФЗ' in text and 'Скачать мои данные' in text


def test_configured_operator_is_rendered():
    stored = json.dumps({'operator': {'name': 'ИП Иванов И. И.', 'inn': '770000000000', 'address': 'Москва',
                                      'email': 'pd@example.test'}, 'version': 3, 'edition_date': '2027-01-10'})
    state = policy(stored)
    assert state.version == 3 and state.edition_date == date(2027, 1, 10) and state.configured is True
    text = render_policy(state)
    assert 'ИП Иванов И. И.' in text and 'pd@example.test' in text and 'Редакция № 3 от 10.01.2027' in text


def test_broken_settings_fall_back_to_defaults():
    for stored in ('not json', json.dumps({'version': 'x'}), json.dumps({'operator': {'email': 'bad'}})):
        state = policy(stored)
        assert state.version >= 1 and isinstance(state.operator, Operator)


def test_operator_validation():
    assert Operator(name='  ООО   «Ромашка» ').name == 'ООО «Ромашка»'
    with pytest.raises(ValidationError):
        Operator(email='not-an-email')


# ---------- серверное требование согласия (app/core/consent_gate.py) ----------

@pytest.fixture
def gate(monkeypatch):
    import core
    from app.core import consent_gate
    consent_gate.forget_all()
    calls = []
    state = {'required': False, 'fail': False}

    async def fake_run(name, dto):
        calls.append((name, dto.me_id, dto.role))
        if state['fail']:
            raise RuntimeError('db down')
        return type('Status', (), {'required': state['required']})()

    monkeypatch.setattr(core, 'run', fake_run)
    yield consent_gate, calls, state
    consent_gate.forget_all()


def test_consent_gate_exempt_actions_exist_in_policy():
    from app.api.access import load_policy
    from app.core.consent_gate import EXEMPT_ACTIONS
    policy = load_policy()
    known = set().union(*policy.values())
    assert EXEMPT_ACTIONS <= known
    # Без согласия ученику и репетитору доступно ровно то, что нужно для согласия и отзыва.
    for role in ('student', 'tutor'):
        assert {'users.consent_status', 'users.consent_accept', 'users.export_me', 'users.delete_me',
                'site.privacy', 'auth.logout', 'auth.refresh'} <= policy[role]


def test_consent_gate_skips_roles_and_exempt_actions(gate):
    consent_gate, calls, state = gate
    state['required'] = True
    for principal, action in (({'user_id': None, 'role': 'guest'}, 'site.blocks'),
                              ({'user_id': 1, 'role': 'admin'}, 'admin.users'),
                              ({'user_id': 1, 'role': 'system'}, 'system.anything'),
                              ({'user_id': 1, 'role': 'student'}, 'users.consent_accept'),
                              ({'user_id': 1, 'role': 'tutor'}, 'users.delete_me')):
        asyncio.run(consent_gate.ensure(principal, action))
    assert calls == []


def test_consent_gate_blocks_without_current_consent(gate):
    from fastbase.errors.codes import DEFAULT_ERROR_CODES, resolve_code
    consent_gate, calls, state = gate
    state['required'] = True
    for _ in range(2):  # отсутствие согласия не запоминается: каждый запрос проверяется заново
        with pytest.raises(consent_gate.ConsentRequiredError) as info:
            asyncio.run(consent_gate.ensure({'user_id': 7, 'role': 'tutor'}, 'tutor.get_my_lessons'))
    assert info.value.http_status == 403
    assert resolve_code(info.value, DEFAULT_ERROR_CODES, 3500) == consent_gate.CONSENT_REQUIRED_CODE == 4033
    assert calls == [('users.consent_status', 7, 'tutor')] * 2
    state['required'] = False  # согласие дано — следующий же запрос проходит
    asyncio.run(consent_gate.ensure({'user_id': 7, 'role': 'tutor'}, 'tutor.get_my_lessons'))


def test_consent_gate_caches_confirmation_until_new_edition(gate, monkeypatch):
    consent_gate, calls, state = gate
    student = {'user_id': 5, 'role': 'student'}
    asyncio.run(consent_gate.ensure(student, 'chat.send'))
    asyncio.run(consent_gate.ensure(student, 'chat.send'))
    assert len(calls) == 1
    state['required'] = True
    consent_gate.forget_all()  # выпуск новой редакции
    with pytest.raises(consent_gate.ConsentRequiredError):
        asyncio.run(consent_gate.ensure(student, 'chat.send'))
    # Подтверждение живёт ограниченное время: правка БД вручную подхватится без перезапуска.
    state['required'] = False
    asyncio.run(consent_gate.ensure(student, 'chat.send'))
    now = consent_gate.time.monotonic()
    monkeypatch.setattr(consent_gate.time, 'monotonic', lambda: now + consent_gate.CONFIRMED_TTL + 1)
    state['required'] = True
    with pytest.raises(consent_gate.ConsentRequiredError):
        asyncio.run(consent_gate.ensure(student, 'chat.send'))


def test_consent_gate_fails_closed_when_check_fails(gate):
    consent_gate, _, state = gate
    state['fail'] = True
    with pytest.raises(consent_gate.ConsentCheckUnavailableError) as info:
        asyncio.run(consent_gate.ensure({'user_id': 9, 'role': 'student'}, 'chat.send'))
    assert info.value.http_status == 503


# ---------- сквозной сценарий на PostgreSQL (отдельная TEST_DB_URL) ----------

@pytest.mark.integration
@pytest.mark.skipif(os.getenv('SHAD_RUN_DB_TESTS') != '1', reason='Set SHAD_RUN_DB_TESTS=1')
def test_personal_data_on_postgresql(monkeypatch, tmp_path):
    from sqlalchemy import create_engine, text

    from scripts.db_config import select_database
    from scripts.migrate import migrate
    for name in ('DB_URL', 'DB_URL_ASYNC'):
        monkeypatch.delenv(name, raising=False)
    url = select_database(test=True)
    migrate()
    from core.scenario_registry import ScenarioRegistry
    from core.utils.security import hash_password
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    from app.main import app
    from app.utils import frontend_log
    from app.utils.admin_audit import hash_admin_key, new_admin_key
    monkeypatch.setattr(ScenarioRegistry, '_scenarios', dict(ScenarioRegistry._scenarios))
    monkeypatch.setattr(frontend_log, 'LOG_FILE', tmp_path / 'frontend.log')
    suffix, key, password = secrets.token_hex(5), new_admin_key(), secrets.token_hex(12)
    engine = create_engine(url, hide_parameters=True)
    with engine.begin() as db:
        saved = db.execute(text('SELECT value FROM platform_settings WHERE key = :k'), {'k': PRIVACY_KEY}).scalar()
    admin_id, created = None, []

    with TestClient(app, raise_server_exceptions=False) as client:
        def request(method, path, token=None, body=None, status=200):
            headers = {'Authorization': 'Bearer ' + token} if token else {}
            response = client.request(method, '/api/v1' + path, headers=headers, json=body)
            assert response.status_code == status, (method, path, response.status_code, response.text)
            return response.json() if response.content else None

        def register(role, name, consent=True, status=200, policy_version=None):
            body = {'role': role, 'username': f'pd_{suffix}_{name}', 'password': password,
                    'full_name': f'ПД {name}', 'email': f'pd_{suffix}_{name}@example.test'}
            if consent is not None:
                body['pd_consent'] = consent
            if policy_version is not None:
                body['pd_policy_version'] = policy_version
            account = request('POST', '/users/register', body=body, status=status)
            if status == 200:
                created.append(account)
            return account

        try:
            with engine.begin() as db:
                db.execute(text('DELETE FROM platform_settings WHERE key = :k'), {'k': PRIVACY_KEY})
                role = db.execute(text("SELECT id FROM roles WHERE name = 'admin'")).scalar_one()
                admin_id = db.execute(text(
                    'INSERT INTO users (role_id, username, personal_number, password_hash, full_name, email, created_at) '
                    'VALUES (:r, :u, :pn, :ph, :n, :e, now()) RETURNING id'),
                    {'r': role, 'u': f'pdadm_{suffix}', 'pn': suffix, 'n': 'ПД Владелец',
                     'ph': asyncio.run(hash_password(secrets.token_urlsafe(16))), 'e': f'pdadm_{suffix}@example.test'}
                ).scalar_one()
                db.execute(text('INSERT INTO admins (user_id, key_hash, key_created_at) VALUES (:id, :h, now())'),
                           {'id': admin_id, 'h': hash_admin_key(key)})
            admin = request('POST', '/auth/admin-key', body={'key': key})['access_token']

            # Политика открыта гостям; без согласия аккаунт не создаётся.
            public = request('GET', '/site/privacy')
            assert public['version'] == 1 and public['configured'] is False and '152-ФЗ' in public['text']
            register('student', 'nocons', consent=None, status=422)
            register('student', 'refused', consent=False, status=422)
            register('student', 'unconfigured', status=409)
            with engine.begin() as db:
                assert db.execute(text('SELECT count(*) FROM users WHERE username LIKE :u'),
                                  {'u': f'pd_{suffix}_%'}).scalar() == 0

            operator = {'name': 'ИП Тестов Т. Т.', 'inn': '770000000001', 'address': 'г. Москва',
                        'email': 'pd@example.test'}
            request('PUT', '/admin/settings/privacy', admin, {'operator': {**operator, 'email': ''}}, status=422)
            first = request('PUT', '/admin/settings/privacy', admin, {'operator': operator})
            assert first['version'] == 2 and first['configured'] is True
            first_text = request('GET', '/site/privacy')['text']
            assert 'pd@example.test' in first_text
            student = register('student', 'student', policy_version=2)
            tutor = register('tutor', 'tutor', policy_version=2)
            st, tt = student['access_token'], tutor['access_token']
            status = request('GET', '/users/me/consent', st)
            assert status['required'] is False and status['accepted_version'] == 2 and status['accepted_at']
            request('GET', '/users/me/consent', admin, status=403)  # администратор — сам оператор

            # Реквизиты оператора — только владелец.
            request('GET', '/admin/settings/privacy', tt, status=403)
            request('PUT', '/admin/settings/privacy', st, {'operator': operator}, status=403)
            request('PUT', '/admin/settings/privacy', admin, {'operator': {**operator, 'email': 'bad'}}, status=422)
            same = request('PUT', '/admin/settings/privacy', admin, {'operator': operator})
            assert same['version'] == first['version']
            assert request('GET', '/users/me/consent', st)['required'] is False
            assert 'ИП Тестов Т. Т.' in request('GET', '/site/privacy')['text']
            request('GET', '/notifications/unread-count', st)  # согласие есть — сервер пропускает
            request('GET', '/notifications/unread-count', tt)

            # Новая редакция: согласие нужно подтвердить заново, устаревшая версия отклоняется.
            edition = request('PUT', '/admin/settings/privacy', admin,
                              {'operator': {**operator, 'email': 'new-pd@example.test'}})
            assert edition['version'] == 3
            second_text = request('GET', '/site/privacy')['text']
            assert 'new-pd@example.test' in second_text
            register('student', 'stale', status=409, policy_version=2)
            status = request('GET', '/users/me/consent', st)
            assert status['required'] is True and status['current_version'] == 3 and status['accepted_version'] == 2
            # Сервер сам не пускает без согласия с новой редакцией, даже мимо интерфейса.
            for token, path in ((st, '/notifications/unread-count'), (st, '/student/me/lessons'),
                                (tt, '/notifications/unread-count'), (tt, '/chat/dialogs')):
                denied = request('GET', path, token, status=403)
                assert denied['error']['code'] == 4033, (path, denied)
            for token in (st, tt):  # открыто: профиль, политика, статус согласия
                request('GET', '/users/me', token)
                request('GET', '/site/privacy', token)
            with client.websocket_connect('/api/v1/chat/ws') as ws:
                ws.send_text(json.dumps({'t': 'hello', 'token': tt}))
                with pytest.raises(WebSocketDisconnect) as closed:
                    ws.receive_text()
                assert closed.value.code == 4403 and closed.value.reason == 'consent required'
            request('POST', '/users/me/consent', st, {'version': 2}, status=409)
            accepted = request('POST', '/users/me/consent', st, {'version': 3})
            assert accepted['required'] is False and accepted['accepted_version'] == 3
            request('POST', '/users/me/consent', st, {'version': 3})  # повтор не плодит записи
            request('GET', '/notifications/unread-count', st)  # после согласия — сразу доступно
            request('GET', '/notifications/unread-count', tt, status=403)
            assert request('GET', '/users/me/consent', tt)['required'] is True  # репетитор ещё не подтвердил
            audit = request('GET', '/admin/audit?action=privacy_policy_update', admin)['items']
            assert len([a for a in audit if a['admin'] == f'pdadm_{suffix}']) == 2

            # Выгрузка: только свои данные, без секретов.
            request('POST', '/users/me/consent', tt, {'version': 3})
            connection = request('POST', '/tutor/configurations', tt, {'student_user_id': student['user_id']})
            request('PATCH', f"/tutor/configurations/{connection['config_id']}", tt,
                    {'student_notes': 'Внутренняя тестовая заметка', 'hourly_rate': 1250})
            exported = request('GET', '/users/me/export', st)
            assert exported['account']['username'] == f'pd_{suffix}_student'
            assert 'password_hash' not in exported['account'] and 'refresh_token' not in exported['account']
            assert [c['policy_version'] for c in exported['sections']['pd_consents']] == [2, 3]
            assert [c['policy_text'] for c in exported['sections']['pd_consents']] == [first_text, second_text]
            assert exported['sections']['settings'] and exported['policy_version'] == 3
            student_link = exported['sections']['tutor_links'][0]
            assert student_link['hourly_rate'] == 1250 and 'student_notes' not in student_link
            tutor_export = request('GET', '/users/me/export', tt)
            assert tutor_export['account']['role'] == 'tutor' and 'lessons' in tutor_export['sections']
            assert tutor_export['sections']['student_links'][0]['student_notes'] == 'Внутренняя тестовая заметка'
            request('GET', '/users/me/export', status=401)

            # Отзыв согласия — удаление аккаунта: журнал согласий удаляется вместе с ним.
            sid = student['user_id']
            request('POST', '/users/me/delete', st, {})
            created.remove(student)
            with engine.begin() as db:
                assert db.execute(text('SELECT count(*) FROM pd_consents WHERE user_id = :u'), {'u': sid}).scalar() == 0
        finally:
            with engine.begin() as db:
                if saved is None:
                    db.execute(text('DELETE FROM platform_settings WHERE key = :k'), {'k': PRIVACY_KEY})
                else:
                    db.execute(text('UPDATE platform_settings SET value = :v WHERE key = :k'),
                               {'k': PRIVACY_KEY, 'v': saved})
                if admin_id:
                    db.execute(text('DELETE FROM admin_audit WHERE admin_user_id = :id'), {'id': admin_id})
                    db.execute(text('DELETE FROM admins WHERE user_id = :id'), {'id': admin_id})
                    db.execute(text('DELETE FROM users WHERE id = :id'), {'id': admin_id})
            engine.dispose()
            for account in created:
                client.post('/api/v1/users/me/delete', headers={'Authorization': 'Bearer ' + account['access_token']},
                            json={})
