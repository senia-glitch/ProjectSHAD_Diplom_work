# Онбординг: каталог сценариев по роли, прогресс пользователя и пост владельца к сценарию.
# Запуск: pytest tests/test_onboarding.py -q
import asyncio
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import NotFoundError  # noqa: E402

from app.scenarios.onboarding.guides import (  # noqa: E402
    BLOCKS, SCENARIOS, AdminOnboardingPosts, AdminOnboardingPostSave, OnboardingAdminActorDTO, OnboardingListScenario,
    OnboardingMeDTO, OnboardingPostSaveDTO, OnboardingProgressDTO, OnboardingProgressScenario,
)

TUTOR, STUDENT, ADMIN = 10, 20, 1


class FakeDb:
    """Две таблицы в памяти: onboarding_progress и platform_settings, плюс журнал админки."""
    def __init__(self):
        self.progress = {}
        self.settings = {}
        self.audit = []

    async def query(self, sql, params=None, **kw):
        params = params or {}
        if sql.startswith('SELECT scenario_key'):
            return [{'scenario_key': k, 'state': v, 'updated_at': None}
                    for (u, k), v in self.progress.items() if u == params['u']]
        if sql.startswith('INSERT INTO onboarding_progress'):
            self.progress[(params['u'], params['k'])] = params['s']
            return [{'user_id': params['u']}]
        if sql.startswith('DELETE FROM onboarding_progress'):
            self.progress.pop((params['u'], params['k']), None)
            return []
        if sql.startswith('SELECT key, value'):
            return [{'key': k, 'value': v, 'updated_at': None} for k, v in self.settings.items()
                    if k.startswith('onboarding:')]
        if sql.startswith('INSERT INTO platform_settings'):
            self.settings[params['k']] = params['v']
            return [{'key': params['k']}]
        if sql.startswith('DELETE FROM platform_settings'):
            self.settings.pop(params['k'], None)
            return []
        raise AssertionError(sql)

    async def create(self, table, data):
        assert table == 'admin_audit'
        self.audit.append(data)
        return data


def run(coro):
    return asyncio.run(coro)


def listing(db, role='tutor', uid=TUTOR):
    return run(OnboardingListScenario(db).execute(OnboardingMeDTO(me_id=uid, role=role))).items


def test_catalog_is_filtered_by_role():
    db = FakeDb()
    tutor = listing(db)
    assert [i.key for i in tutor] == [s['key'] for s in SCENARIOS if s['role'] == 'tutor']
    assert tutor[0].block_title == 'Ученики' and tutor[0].state is None and tutor[0].post == ''
    student = listing(db, 'student', STUDENT)
    assert [i.key for i in student] == [s['key'] for s in SCENARIOS if s['role'] == 'student']
    assert student and not {i.key for i in student} & {i.key for i in tutor}
    # У каждого блока каталога есть название, у каждой роли — сценарии во всех её блоках.
    assert all(s['block'] in BLOCKS for s in SCENARIOS)


def test_progress_done_and_replay_reset():
    db = FakeDb()
    step = OnboardingProgressScenario(db)
    items = run(step.execute(OnboardingProgressDTO(me_id=TUTOR, role='tutor', key='students.link', state='done'))).items
    assert items[0].state == 'done'
    # Чужой прогресс не виден другому пользователю.
    assert listing(db, uid=TUTOR + 1)[0].state is None
    items = run(step.execute(OnboardingProgressDTO(me_id=TUTOR, role='tutor', key='students.link', state=None))).items
    assert items[0].state is None


def test_progress_rejects_unknown_or_foreign_role_scenario():
    db = FakeDb()
    step = OnboardingProgressScenario(db)
    with pytest.raises(NotFoundError):
        run(step.execute(OnboardingProgressDTO(me_id=TUTOR, role='tutor', key='nope', state='done')))
    with pytest.raises(NotFoundError):
        run(step.execute(OnboardingProgressDTO(me_id=STUDENT, role='student', key='students.link', state='done')))
    assert db.progress == {}


def test_admin_post_is_shown_to_users_and_audited():
    db = FakeDb()
    save = AdminOnboardingPostSave(db)
    body = '  Смотрите видео: ![Урок](https://www.youtube.com/watch?v=dQw4w9WgXcQ)  '
    view = run(save.execute(OnboardingPostSaveDTO(actor_id=ADMIN, key='students.link', body=body)))
    assert view.post == body.strip()
    assert json.loads(db.settings['onboarding:students.link']) == body.strip()
    assert listing(db)[0].post == body.strip()
    assert db.audit[-1]['action'] == 'onboarding_post_update'
    posts = run(AdminOnboardingPosts(db).execute(OnboardingAdminActorDTO(actor_id=ADMIN))).items
    assert posts[0].key == 'students.link' and posts[0].role == 'tutor' and posts[0].post == body.strip()
    # Пустой текст убирает пост.
    run(save.execute(OnboardingPostSaveDTO(actor_id=ADMIN, key='students.link', body='   ')))
    assert db.settings == {} and listing(db)[0].post == ''


def test_admin_post_unknown_scenario():
    with pytest.raises(NotFoundError):
        run(AdminOnboardingPostSave(FakeDb()).execute(OnboardingPostSaveDTO(actor_id=ADMIN, key='x.y', body='a')))


def test_frontend_catalog_matches_server_catalog():
    """Шаги сценариев живут во фронтенде: каждый серверный сценарий должен иметь шаги, и наоборот."""
    source = (ROOT / 'frontend/src/ui/composables/onboardingCatalog.js').read_text(encoding='utf-8')
    front = set(re.findall(r"^\s{2}'([a-z_]+\.[a-z_]+)': \{", source, re.M))
    assert front == {s['key'] for s in SCENARIOS}
