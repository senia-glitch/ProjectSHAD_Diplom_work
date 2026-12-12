"""Онбординг: сквозные сценарии-подсказки по блокам системы.

Каталог сценариев (ключ, блок, роль, название) задаёт код: шаги и подсвечиваемые элементы
живут во фронтенде рядом с интерфейсом. Сервер хранит две вещи:
- прогресс пользователя по сценарию (onboarding_progress): пройден или скрыт; удаление
  записи — «пройти снова»;
- пост владельца к сценарию (platform_settings, ключ onboarding:<сценарий>): Markdown,
  как в блоге, — поясняющий текст и видео-урок. Пустой текст удаляет пост.
"""
import json
from datetime import datetime, timezone
from typing import Literal

from core import BaseScenario, NotFoundError, register_scenario
from pydantic import BaseModel, Field

from app.utils.admin_audit import audit

POST_MAX = 20000
POST_PREFIX = 'onboarding:'

BLOCKS = {
    'students': 'Ученики',
    'tutors': 'Репетиторы',
    'schedule': 'Расписание',
    'roadmap': 'Дорожная карта',
    'messages': 'Сообщения',
    'boards': 'Доски',
    'testing': 'Тесты',
    'blog': 'Блог',
    'finance': 'Финансы',
    'settings': 'Настройки',
}


def _s(key, block, role, title, summary):
    return {'key': key, 'block': block, 'role': role, 'title': title, 'summary': summary}


# Только основное в каждом блоке. Порядок — порядок показа в справке блока.
SCENARIOS = (
    # репетитор
    _s('students.link', 'students', 'tutor', 'Связаться с учеником',
       'Заявка по личному коду ученика, ответ ученика и условия занятий.'),
    _s('schedule.create_lesson', 'schedule', 'tutor', 'Назначить урок',
       'Разовые и регулярные уроки, индивидуальные и групповые.'),
    _s('schedule.booking_windows', 'schedule', 'tutor', 'Открыть окна для самозаписи',
       'Время, в которое ученики сами записываются на урок.'),
    _s('schedule.run_lesson', 'schedule', 'tutor', 'Провести урок',
       'Вход на занятие, доска урока и итог для ученика.'),
    _s('roadmap.homework', 'roadmap', 'tutor', 'Задать домашнее задание',
       'Карточка задания со сроком в дорожной карте ученика.'),
    _s('messages.write', 'messages', 'tutor', 'Написать ученику',
       'Переписка с учениками в реальном времени.'),
    _s('boards.create', 'boards', 'tutor', 'Создать доску и пригласить ученика',
       'Свободная доска для занятий вне расписания: вход по коду.'),
    _s('testing.create', 'testing', 'tutor', 'Создать тест и открыть его ученику',
       'Задания с автопроверкой, доступ ученикам и проверка результатов.'),
    _s('blog.publish', 'blog', 'tutor', 'Опубликовать запись в блоге',
       'Запись для учеников и гостей сайта, комментарии под ней.'),
    _s('finance.payments', 'finance', 'tutor', 'Отметить оплату урока',
       'Реестр оплат по урокам: отметка оплаты, собранное и долг.'),
    _s('settings.defaults', 'settings', 'tutor', 'Настроить условия по умолчанию',
       'Ставка, ссылка на занятия и правила записи для новых учеников.'),
    # ученик
    _s('tutors.link', 'tutors', 'student', 'Связаться с репетитором',
       'Личный код, заявка от репетитора или ваша, условия занятий.'),
    _s('schedule.book', 'schedule', 'student', 'Записаться на урок',
       'Свободные окна репетитора и запись в них.'),
    _s('schedule.join_lesson', 'schedule', 'student', 'Прийти на урок',
       'Ссылка на занятие, доска урока и итог от репетитора.'),
    _s('roadmap.homework_done', 'roadmap', 'student', 'Выполнить домашнее задание',
       'Задания со сроками и отметка о выполнении.'),
    _s('messages.write_tutor', 'messages', 'student', 'Написать репетитору',
       'Переписка с репетиторами в реальном времени.'),
    _s('boards.join', 'boards', 'student', 'Войти на доску',
       'Совместная доска по коду от репетитора.'),
    _s('testing.take', 'testing', 'student', 'Пройти тест',
       'Тест от репетитора, отправка ответов и результат.'),
    _s('blog.comment', 'blog', 'student', 'Обсудить запись репетитора',
       'Записи блогов и комментарии к ним.'),
)
BY_KEY = {s['key']: s for s in SCENARIOS}
State = Literal['done', 'dismissed']


class OnboardingMeDTO(BaseModel):
    me_id: int = Field(gt=0)
    role: str


class OnboardingProgressDTO(OnboardingMeDTO):
    key: str = Field(min_length=1, max_length=64)
    state: State | None = None  # None — сбросить прогресс («пройти снова»)


class OnboardingItem(BaseModel):
    key: str
    block: str
    block_title: str
    title: str
    summary: str
    state: State | None = None
    state_at: datetime | None = None
    post: str = ''


class OnboardingList(BaseModel):
    items: list[OnboardingItem]


class OnboardingAdminActorDTO(BaseModel):
    actor_id: int = Field(gt=0)
    ip: str | None = None


class OnboardingPostSaveDTO(OnboardingAdminActorDTO):
    key: str = Field(min_length=1, max_length=64)
    body: str = Field(default='', max_length=POST_MAX)


class OnboardingPostView(BaseModel):
    key: str
    block: str
    block_title: str
    role: str
    title: str
    summary: str
    post: str = ''
    updated_at: datetime | None = None


class OnboardingPostList(BaseModel):
    items: list[OnboardingPostView]


def _post_text(raw) -> str:
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return ''
    return value if isinstance(value, str) else ''


async def _posts(db) -> dict[str, dict]:
    rows = await db.query("SELECT key, value, updated_at FROM platform_settings WHERE key LIKE 'onboarding:%'", {})
    return {r['key'][len(POST_PREFIX):]: {'post': _post_text(r['value']), 'updated_at': r['updated_at']}
            for r in rows}


def _scenario(key: str, role: str | None = None) -> dict:
    item = BY_KEY.get(key)
    if not item or (role is not None and item['role'] != role):
        raise NotFoundError('Onboarding scenario not found')
    return item


@register_scenario('onboarding.list', dto=OnboardingMeDTO, response=OnboardingList)
class OnboardingListScenario(BaseScenario):
    """Сценарии роли с прогрессом пользователя и постом владельца."""
    async def execute(self, dto):
        mine = [s for s in SCENARIOS if s['role'] == dto.role]
        if not mine:
            return OnboardingList(items=[])
        rows = await self._db.query(
            'SELECT scenario_key, state, updated_at FROM onboarding_progress WHERE user_id = :u', {'u': dto.me_id})
        progress = {r['scenario_key']: r for r in rows}
        posts = await _posts(self._db)
        items = []
        for s in mine:
            p = progress.get(s['key'])
            items.append(OnboardingItem(
                key=s['key'], block=s['block'], block_title=BLOCKS[s['block']], title=s['title'],
                summary=s['summary'], state=p['state'] if p else None, state_at=p['updated_at'] if p else None,
                post=posts.get(s['key'], {}).get('post', '')))
        return OnboardingList(items=items)


@register_scenario('onboarding.progress', dto=OnboardingProgressDTO, response=OnboardingList)
class OnboardingProgressScenario(BaseScenario):
    """Отметить сценарий пройденным или скрытым; state = null — сбросить («пройти снова»)."""
    async def execute(self, dto):
        _scenario(dto.key, dto.role)
        if dto.state is None:
            await self._db.query('DELETE FROM onboarding_progress WHERE user_id = :u AND scenario_key = :k '
                                 'RETURNING user_id', {'u': dto.me_id, 'k': dto.key}, channel='write')
        else:
            await self._db.query(
                'INSERT INTO onboarding_progress (user_id, scenario_key, state, updated_at) VALUES (:u, :k, :s, :now) '
                'ON CONFLICT (user_id, scenario_key) DO UPDATE SET state = EXCLUDED.state, '
                'updated_at = EXCLUDED.updated_at RETURNING user_id',
                {'u': dto.me_id, 'k': dto.key, 's': dto.state, 'now': datetime.now(timezone.utc)}, channel='write')
        return await OnboardingListScenario(self._db).execute(OnboardingMeDTO(me_id=dto.me_id, role=dto.role))


def _admin_view(s: dict, posts: dict) -> OnboardingPostView:
    p = posts.get(s['key'], {})
    return OnboardingPostView(key=s['key'], block=s['block'], block_title=BLOCKS[s['block']], role=s['role'],
                              title=s['title'], summary=s['summary'], post=p.get('post', ''),
                              updated_at=p.get('updated_at'))


@register_scenario('admin_onboarding_posts', dto=OnboardingAdminActorDTO, response=OnboardingPostList)
class AdminOnboardingPosts(BaseScenario):
    async def execute(self, dto):
        posts = await _posts(self._db)
        return OnboardingPostList(items=[_admin_view(s, posts) for s in SCENARIOS])


@register_scenario('admin_onboarding_post_save', dto=OnboardingPostSaveDTO, response=OnboardingPostView)
class AdminOnboardingPostSave(BaseScenario):
    """Пост владельца к сценарию: Markdown с пояснением и видео. Пустой текст — убрать пост."""
    async def execute(self, dto):
        scenario = _scenario(dto.key)
        body = dto.body.strip()
        before = (await _posts(self._db)).get(dto.key, {}).get('post', '')
        setting = POST_PREFIX + dto.key
        if body:
            await self._db.query(
                'INSERT INTO platform_settings (key, value, updated_at, updated_by) VALUES (:k, :v, :now, :by) '
                'ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at, '
                'updated_by = EXCLUDED.updated_by RETURNING key',
                {'k': setting, 'v': json.dumps(body, ensure_ascii=False), 'now': datetime.now(timezone.utc),
                 'by': dto.actor_id}, channel='write')
        else:
            await self._db.query('DELETE FROM platform_settings WHERE key = :k RETURNING key', {'k': setting},
                                 channel='write')
        await audit(self._db, dto.actor_id, 'onboarding_post_update', 'platform_settings:' + setting,
                    {'chars_before': len(before), 'chars_after': len(body)}, dto.ip)
        return _admin_view(scenario, await _posts(self._db))
