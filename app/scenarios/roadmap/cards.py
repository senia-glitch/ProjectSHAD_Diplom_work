"""Дорожная карта ученика у репетитора.

Карта пары «репетитор — ученик» — линейная цепочка карточек (порядок — position).
Каждая карточка стоит на одной из четырёх дорожек: inbox (не распределено),
planned (запланировано), progress (в процессе), done (выполнено). Карточка хранит
Markdown-текст, дату создания и, по желанию, урок пары и/или тест репетитора.

Карточки ничего не диктуют: репетитор свободно создаёт, правит, переносит и удаляет
их. Когда ученик становится участником урока (урок создан, заявка подтверждена,
ученик записан на групповой урок), карта получает карточку этого урока один раз:
отметка roadmap_lesson_marks не даёт восстановить удалённую карточку.

Карточка может быть домашним заданием: срок сдачи и отметка ученика «выполнил»
с коротким комментарием — единственное, что ученик меняет на карте. К карточке
урока показывается итог урока (lesson_summaries, пишет репетитор на странице урока).

Ученик видит карту каждого своего репетитора, но меняет только отметки ДЗ. Пока связь
действует (configurations.status = ACTIVE), репетитор может править карту; после
её удаления карта с карточками остаётся доступной обоим только для чтения.
"""
import logging
from datetime import date, datetime, timezone

from core import BaseScenario, ConflictError, NotFoundError, ValidationError, register_scenario
from pydantic import BaseModel, Field, field_validator

from app.core.exceptions import ForbiddenError
from app.utils.clock import to_utc_naive, utc_now
from app.utils.json_codec import parse_value
from app.utils.lessons import resolve_lesson_status
from app.utils.notifications import notify_user
from app.utils.participants import cancellation_of

log = logging.getLogger('app.roadmap')

LANES = ('inbox', 'planned', 'progress', 'done')
TEXT_MAX = 20000
NOTE_MAX = 2000
DUE_PATTERN = r'^(\d{4}-\d{2}-\d{2})?$'
MAX_CARDS = 500
OPTIONS_LIMIT = 200
# Заявка (PENDING) ещё не урок, отклонённая заявка (REJECTED) не состоялась: карточек не дают.
NO_CARD_STATUSES = ('PENDING', 'REJECTED')


def _now():
    return datetime.now(timezone.utc)


# ---------- DTO ----------

class TutorPairDTO(BaseModel):
    me_id: int = Field(gt=0)
    student_user_id: int = Field(gt=0)


class StudentPairDTO(BaseModel):
    me_id: int = Field(gt=0)
    tutor_user_id: int = Field(gt=0)


class MeDTO(BaseModel):
    me_id: int = Field(gt=0)


def _clean_text(value):
    if value is None:
        return value
    return value.replace('\r\n', '\n').strip()


class CardCreateDTO(TutorPairDTO):
    lane: str = Field(default='inbox', pattern='^(inbox|planned|progress|done)$')
    text: str = Field(default='', max_length=TEXT_MAX)
    lesson_id: int | None = Field(default=None, gt=0)
    quiz_id: int | None = Field(default=None, gt=0)
    is_homework: bool = False
    due_date: date | None = None

    @field_validator('text')
    @classmethod
    def clean_text(cls, value):
        return _clean_text(value)


class CardUpdateDTO(BaseModel):
    """Поля None не меняются; lesson_id/quiz_id = 0 — открепить урок/тест;
    due_date = '' — убрать срок; reset_done — снять отметку ученика (вернуть на доработку)."""
    me_id: int = Field(gt=0)
    card_id: int = Field(gt=0)
    lane: str | None = Field(default=None, pattern='^(inbox|planned|progress|done)$')
    text: str | None = Field(default=None, max_length=TEXT_MAX)
    lesson_id: int | None = Field(default=None, ge=0)
    quiz_id: int | None = Field(default=None, ge=0)
    is_homework: bool | None = None
    due_date: str | None = Field(default=None, pattern=DUE_PATTERN)
    reset_done: bool = False

    @field_validator('text')
    @classmethod
    def clean_text(cls, value):
        return _clean_text(value)

    @field_validator('due_date')
    @classmethod
    def valid_due(cls, value):
        if value:
            date.fromisoformat(value)
        return value


class CardDTO(BaseModel):
    me_id: int = Field(gt=0)
    card_id: int = Field(gt=0)


class DoneDTO(CardDTO):
    note: str = Field(default='', max_length=NOTE_MAX)

    @field_validator('note')
    @classmethod
    def clean_note(cls, value):
        return _clean_text(value)


class ReorderDTO(TutorPairDTO):
    card_ids: list[int] = Field(max_length=MAX_CARDS)


class CardLesson(BaseModel):
    id: int
    start_time: datetime
    end_time: datetime
    status: str
    is_group: bool = False
    # Запись ученика на урок отменена (сам урок мог состояться у других участников).
    cancelled_for_student: bool = False
    # Итог урока (Markdown), если репетитор его написал.
    summary: str | None = None


class QuizResult(BaseModel):
    attempt_id: int
    score: float
    max_score: float
    grade: str | None = None
    reviewed: bool = False
    submitted_at: datetime


class CardQuiz(BaseModel):
    id: int
    title: str
    # Ученику открыт доступ к тесту (доступ выдаётся в разделе «Тесты»).
    available: bool = False
    last_result: QuizResult | None = None


class Homework(BaseModel):
    due_date: date | None = None
    done_at: datetime | None = None
    note: str | None = None


class Card(BaseModel):
    id: int
    lane: str
    position: int
    text: str
    created_at: datetime
    updated_at: datetime
    lesson: CardLesson | None = None
    quiz: CardQuiz | None = None
    # Не None — карточка является домашним заданием.
    homework: Homework | None = None


class Person(BaseModel):
    user_id: int
    name: str
    avatar: str | None = None


class Roadmap(BaseModel):
    tutor: Person
    student: Person
    can_edit: bool
    cards: list[Card]


class RoadmapPartner(BaseModel):
    tutor: Person
    linked: bool
    cards: int = 0


class RoadmapPartnerList(BaseModel):
    items: list[RoadmapPartner]


class LessonOption(BaseModel):
    id: int
    start_time: datetime
    end_time: datetime
    status: str
    is_group: bool = False


class QuizOption(BaseModel):
    id: int
    title: str


class RoadmapOptions(BaseModel):
    lessons: list[LessonOption]
    quizzes: list[QuizOption]


class HomeworkItem(BaseModel):
    tutor: Person
    linked: bool
    card: Card


class HomeworkList(BaseModel):
    items: list[HomeworkItem]


class Deleted(BaseModel):
    id: int


class Reordered(BaseModel):
    card_ids: list[int]


# ---------- пара и права ----------

async def _link_status(db, tutor_uid: int, student_uid: int) -> str | None:
    rows = await db.query(
        'SELECT c.status FROM configurations c JOIN tutors t ON t.id = c.tutor_id '
        'JOIN students s ON s.id = c.student_id WHERE t.user_id = :t AND s.user_id = :s',
        {'t': tutor_uid, 's': student_uid})
    if not rows:
        return None
    return rows[0]['status'] or 'ACTIVE'


async def _has_cards(db, tutor_uid: int, student_uid: int) -> bool:
    rows = await db.query(
        'SELECT 1 AS x FROM roadmap_cards WHERE tutor_user_id = :t AND student_user_id = :s LIMIT 1',
        {'t': tutor_uid, 's': student_uid})
    return bool(rows)


async def _readable(db, tutor_uid: int, student_uid: int) -> bool:
    """Карта видна, пока есть связь (любая) или на ней остались карточки. Возвращает «можно править»."""
    status = await _link_status(db, tutor_uid, student_uid)
    if status is None and not await _has_cards(db, tutor_uid, student_uid):
        raise NotFoundError('Дорожная карта не найдена')
    return status == 'ACTIVE'


async def _writable(db, tutor_uid: int, student_uid: int) -> None:
    status = await _link_status(db, tutor_uid, student_uid)
    if status is None:
        if await _has_cards(db, tutor_uid, student_uid):
            raise ForbiddenError('Связи с учеником нет — карта доступна только для чтения')
        raise NotFoundError('Ученик не найден среди ваших учеников')
    if status != 'ACTIVE':
        raise ForbiddenError('Связь с учеником ещё не подтверждена — карту пока нельзя менять')


async def _own_card(db, me_id: int, card_id: int) -> dict:
    rows = await db.query('SELECT * FROM roadmap_cards WHERE id = :id AND tutor_user_id = :t',
                          {'id': card_id, 't': me_id})
    if not rows:
        raise NotFoundError('Карточка не найдена')
    return rows[0]


async def _check_lesson(db, tutor_uid: int, student_uid: int, lesson_id: int) -> None:
    rows = await db.query(
        'SELECT l.id FROM lessons l JOIN tutors t ON t.id = l.tutor_id '
        'JOIN lesson_participants lp ON lp.lesson_id = l.id JOIN students s ON s.id = lp.student_id '
        'WHERE l.id = :lid AND t.user_id = :t AND s.user_id = :s',
        {'lid': lesson_id, 't': tutor_uid, 's': student_uid})
    if not rows:
        raise ValidationError('Урок не найден среди уроков этого ученика')


async def _check_quiz(db, tutor_uid: int, quiz_id: int) -> None:
    rows = await db.query('SELECT id FROM quizzes WHERE id = :q AND owner_id = :t',
                          {'q': quiz_id, 't': tutor_uid})
    if not rows:
        raise ValidationError('Тест не найден среди ваших тестов')


async def _person(db, user_id: int) -> Person:
    rows = await db.query('SELECT id, full_name, avatar_url FROM users WHERE id = :id', {'id': user_id})
    if not rows:
        raise NotFoundError('Пользователь не найден')
    return Person(user_id=rows[0]['id'], name=rows[0]['full_name'], avatar=rows[0].get('avatar_url'))


def _dt(value) -> datetime:
    if isinstance(value, datetime):
        return to_utc_naive(value)
    return datetime.fromisoformat(str(value).replace(' ', 'T'))


def _lesson_status(row: dict, now: datetime) -> str:
    current = row.get('lesson_status') or 'SCHEDULED'
    return resolve_lesson_status(current, _dt(row['start_time']), _dt(row['end_time']), now) or current


CARDS_SQL = (
    'SELECT c.*, l.start_time, l.end_time, l.status AS lesson_status, l.is_group, '
    'lp.participant_settings, q.title AS quiz_title, ls.text AS lesson_summary, '
    '(qa.id IS NOT NULL) AS quiz_open '
    'FROM roadmap_cards c '
    'LEFT JOIN lessons l ON l.id = c.lesson_id '
    'LEFT JOIN lesson_summaries ls ON ls.lesson_id = c.lesson_id '
    'LEFT JOIN students s ON s.user_id = c.student_user_id '
    'LEFT JOIN lesson_participants lp ON lp.lesson_id = c.lesson_id AND lp.student_id = s.id '
    'LEFT JOIN quizzes q ON q.id = c.quiz_id '
    'LEFT JOIN quiz_access qa ON qa.quiz_id = c.quiz_id AND qa.student_id = c.student_user_id '
)


async def _cards(db, tutor_uid: int, student_uid: int) -> list[Card]:
    rows = await db.query(
        CARDS_SQL + 'WHERE c.tutor_user_id = :t AND c.student_user_id = :s ORDER BY c.position, c.id',
        {'t': tutor_uid, 's': student_uid})
    return await _build_cards(db, rows, student_uid)


async def _build_cards(db, rows: list[dict], student_uid: int) -> list[Card]:
    """Строки CARDS_SQL одного ученика → карточки с уроком, итогом, тестом и ДЗ."""
    quiz_ids = sorted({r['quiz_id'] for r in rows if r.get('quiz_id')})
    attempts = {}
    if quiz_ids:
        found = await db.query(
            'SELECT DISTINCT ON (quiz_id) id, quiz_id, score, max_score, auto_grade, teacher_grade, '
            'submitted_at, reviewed_at FROM quiz_attempts WHERE student_id = :s AND quiz_id = ANY(:ids) '
            'ORDER BY quiz_id, submitted_at DESC, id DESC', {'s': student_uid, 'ids': quiz_ids})
        attempts = {a['quiz_id']: a for a in found}
    now = utc_now()
    cards = []
    for r in rows:
        lesson = None
        if r.get('lesson_id') and r.get('start_time') is not None:
            settings = parse_value(r.get('participant_settings'), 'dict')
            lesson = CardLesson(
                id=r['lesson_id'], start_time=r['start_time'], end_time=r['end_time'],
                status=_lesson_status(r, now), is_group=bool(r.get('is_group')),
                cancelled_for_student=cancellation_of(settings) is not None,
                summary=r.get('lesson_summary') or None)
        quiz = None
        if r.get('quiz_id') and r.get('quiz_title') is not None:
            a = attempts.get(r['quiz_id'])
            result = None
            if a:
                result = QuizResult(
                    attempt_id=a['id'], score=a['score'], max_score=a['max_score'],
                    grade=a.get('teacher_grade') or a.get('auto_grade'),
                    reviewed=a.get('reviewed_at') is not None, submitted_at=a['submitted_at'])
            quiz = CardQuiz(id=r['quiz_id'], title=r['quiz_title'], available=bool(r.get('quiz_open')),
                            last_result=result)
        homework = None
        if r.get('is_homework'):
            homework = Homework(due_date=r.get('due_date'), done_at=r.get('done_at'), note=r.get('done_note') or None)
        cards.append(Card(id=r['id'], lane=r['lane'], position=r['position'], text=r['text'] or '',
                          created_at=r['created_at'], updated_at=r['updated_at'], lesson=lesson, quiz=quiz,
                          homework=homework))
    return cards


async def _card(db, tutor_uid: int, student_uid: int, card_id: int) -> Card:
    for card in await _cards(db, tutor_uid, student_uid):
        if card.id == card_id:
            return card
    raise NotFoundError('Карточка не найдена')


# ---------- автоматические карточки уроков ----------

ISSUE_SQL = (
    'WITH parts AS ('
    ' SELECT l.id AS lesson_id, t.user_id AS tutor_uid, s.user_id AS student_uid'
    ' FROM lessons l JOIN tutors t ON t.id = l.tutor_id'
    ' JOIN lesson_participants lp ON lp.lesson_id = l.id JOIN students s ON s.id = lp.student_id'
    ' WHERE l.id = :lid AND COALESCE(l.status, \'SCHEDULED\') NOT IN (\'PENDING\', \'REJECTED\')'
    '), mark AS ('
    ' INSERT INTO roadmap_lesson_marks (lesson_id, student_user_id, created_at)'
    ' SELECT lesson_id, student_uid, :now FROM parts'
    ' ON CONFLICT DO NOTHING RETURNING lesson_id, student_user_id'
    ') '
    'INSERT INTO roadmap_cards (tutor_user_id, student_user_id, lane, position, text, lesson_id, created_at, updated_at) '
    'SELECT p.tutor_uid, m.student_user_id, \'inbox\', '
    ' COALESCE((SELECT MAX(c.position) FROM roadmap_cards c'
    '  WHERE c.tutor_user_id = p.tutor_uid AND c.student_user_id = m.student_user_id), 0) + 1, '
    ' \'\', m.lesson_id, :now, :now '
    'FROM mark m JOIN parts p ON p.student_uid = m.student_user_id '
    'RETURNING id'
)


async def issue_lesson_cards(db, lesson_id: int) -> int:
    """Выдать карточки урока его участникам, которые ещё их не получали.

    Вызывается после того, как ученик стал участником урока или заявка подтверждена.
    Один SQL-запрос: отметка и карточка появляются вместе, повтор ничего не создаёт.
    Ошибка карты не должна ломать работу с уроком, поэтому она только пишется в журнал.
    """
    try:
        rows = await db.query(ISSUE_SQL, {'lid': lesson_id, 'now': _now()}, channel='write')
        return len(rows or [])
    except Exception:
        log.exception('Roadmap cards for lesson %s were not issued', lesson_id)
        return 0


# ---------- сценарии ----------

@register_scenario('roadmap.tutor_view', dto=TutorPairDTO, response=Roadmap)
class TutorView(BaseScenario):
    """Карта ученика глазами репетитора."""
    async def execute(self, dto):
        can_edit = await _readable(self._db, dto.me_id, dto.student_user_id)
        return Roadmap(tutor=await _person(self._db, dto.me_id),
                       student=await _person(self._db, dto.student_user_id),
                       can_edit=can_edit, cards=await _cards(self._db, dto.me_id, dto.student_user_id))


@register_scenario('roadmap.student_view', dto=StudentPairDTO, response=Roadmap)
class StudentView(BaseScenario):
    """Своя карта у репетитора — только просмотр."""
    async def execute(self, dto):
        await _readable(self._db, dto.tutor_user_id, dto.me_id)
        return Roadmap(tutor=await _person(self._db, dto.tutor_user_id),
                       student=await _person(self._db, dto.me_id),
                       can_edit=False, cards=await _cards(self._db, dto.tutor_user_id, dto.me_id))


@register_scenario('roadmap.student_maps', dto=MeDTO, response=RoadmapPartnerList)
class StudentMaps(BaseScenario):
    """Репетиторы ученика, у которых есть его карта (связь или оставшиеся карточки)."""
    async def execute(self, dto):
        links = await self._db.query(
            'SELECT t.user_id AS tutor_uid, c.status FROM configurations c JOIN tutors t ON t.id = c.tutor_id '
            'JOIN students s ON s.id = c.student_id WHERE s.user_id = :me', {'me': dto.me_id})
        counts = await self._db.query(
            'SELECT tutor_user_id, count(*) AS n FROM roadmap_cards WHERE student_user_id = :me '
            'GROUP BY tutor_user_id', {'me': dto.me_id})
        linked = {r['tutor_uid']: (r['status'] or 'ACTIVE') == 'ACTIVE' for r in links}
        cards = {r['tutor_user_id']: int(r['n']) for r in counts}
        ids = set(linked) | set(cards)
        if not ids:
            return RoadmapPartnerList(items=[])
        users = await self._db.query('SELECT id, full_name, avatar_url FROM users WHERE id = ANY(:ids)',
                                     {'ids': sorted(ids)})
        items = [RoadmapPartner(tutor=Person(user_id=u['id'], name=u['full_name'], avatar=u.get('avatar_url')),
                                linked=linked.get(u['id'], False), cards=cards.get(u['id'], 0)) for u in users]
        items.sort(key=lambda p: (not p.linked, p.tutor.name.lower()))
        return RoadmapPartnerList(items=items)


@register_scenario('roadmap.options', dto=TutorPairDTO, response=RoadmapOptions)
class Options(BaseScenario):
    """Что можно прикрепить к карточке: уроки этого ученика и свои тесты."""
    async def execute(self, dto):
        await _readable(self._db, dto.me_id, dto.student_user_id)
        lessons = await self._db.query(
            'SELECT l.id, l.start_time, l.end_time, l.status AS lesson_status, l.is_group FROM lessons l '
            'JOIN tutors t ON t.id = l.tutor_id JOIN lesson_participants lp ON lp.lesson_id = l.id '
            'JOIN students s ON s.id = lp.student_id WHERE t.user_id = :t AND s.user_id = :s '
            "AND COALESCE(l.status, 'SCHEDULED') NOT IN ('PENDING', 'REJECTED') "
            'ORDER BY l.start_time DESC LIMIT :lim',
            {'t': dto.me_id, 's': dto.student_user_id, 'lim': OPTIONS_LIMIT})
        quizzes = await self._db.query(
            'SELECT id, title FROM quizzes WHERE owner_id = :t ORDER BY updated_at DESC, id DESC LIMIT :lim',
            {'t': dto.me_id, 'lim': OPTIONS_LIMIT})
        now = utc_now()
        return RoadmapOptions(
            lessons=[LessonOption(id=r['id'], start_time=r['start_time'], end_time=r['end_time'],
                                  status=_lesson_status(r, now), is_group=bool(r.get('is_group')))
                     for r in lessons],
            quizzes=[QuizOption(id=q['id'], title=q['title']) for q in quizzes])


# ---------- уведомления ученику о домашних заданиях ----------

def _due_label(due) -> str:
    if not due:
        return ''
    if isinstance(due, str):
        due = date.fromisoformat(due)
    return f' к {due.strftime("%d.%m.%Y")}'


async def _notify_homework(db, tutor_uid: int, student_uid: int, ntype: str, due=None) -> None:
    """Ученик узнаёт о новом задании и о возврате на доработку; ссылка — его страница «Домашние задания»."""
    tutor = await _person(db, tutor_uid)
    if ntype == 'homework_assigned':
        text = f'Репетитор {tutor.name} задал(а) домашнее задание{_due_label(due)}'
    else:
        text = f'Репетитор {tutor.name} вернул(а) домашнее задание на доработку{_due_label(due)}'
    await notify_user(db, student_uid, ntype, text)


@register_scenario('roadmap.create_card', dto=CardCreateDTO, response=Card)
class CreateCard(BaseScenario):
    """Новая карточка в конце цепочки; о новом домашнем задании ученик получает уведомление."""
    async def execute(self, dto):
        await _writable(self._db, dto.me_id, dto.student_user_id)
        if dto.lesson_id:
            await _check_lesson(self._db, dto.me_id, dto.student_user_id, dto.lesson_id)
        if dto.quiz_id:
            await _check_quiz(self._db, dto.me_id, dto.quiz_id)
        now = _now()
        rows = await self._db.query(
            'INSERT INTO roadmap_cards (tutor_user_id, student_user_id, lane, position, text, lesson_id, quiz_id, '
            'is_homework, due_date, created_at, updated_at) '
            'SELECT :t, :s, :lane, COALESCE(MAX(position), 0) + 1, :text, :lesson, :quiz, :hw, :due, :now, :now '
            'FROM roadmap_cards WHERE tutor_user_id = :t AND student_user_id = :s '
            'HAVING count(*) < :cap RETURNING id',
            {'t': dto.me_id, 's': dto.student_user_id, 'lane': dto.lane, 'text': dto.text,
             'lesson': dto.lesson_id, 'quiz': dto.quiz_id, 'hw': dto.is_homework,
             'due': dto.due_date if dto.is_homework else None, 'now': now, 'cap': MAX_CARDS}, channel='write')
        if not rows:
            raise ValidationError(f'На карте не может быть больше {MAX_CARDS} карточек')
        if dto.is_homework:
            await _notify_homework(self._db, dto.me_id, dto.student_user_id, 'homework_assigned', dto.due_date)
        return await _card(self._db, dto.me_id, dto.student_user_id, rows[0]['id'])


@register_scenario('roadmap.update_card', dto=CardUpdateDTO, response=Card)
class UpdateCard(BaseScenario):
    """Текст, дорожка, урок и тест карточки. Ученик получает уведомление, когда карточка становится
    домашним заданием и когда репетитор возвращает выполненное задание на доработку."""
    async def execute(self, dto):
        card = await _own_card(self._db, dto.me_id, dto.card_id)
        student = card['student_user_id']
        await _writable(self._db, dto.me_id, student)
        changes = {}
        if dto.lane is not None:
            changes['lane'] = dto.lane
        if dto.text is not None:
            changes['text'] = dto.text
        if dto.lesson_id is not None:
            if dto.lesson_id:
                await _check_lesson(self._db, dto.me_id, student, dto.lesson_id)
            changes['lesson_id'] = dto.lesson_id or None
        if dto.quiz_id is not None:
            if dto.quiz_id:
                await _check_quiz(self._db, dto.me_id, dto.quiz_id)
            changes['quiz_id'] = dto.quiz_id or None
        homework = card.get('is_homework') if dto.is_homework is None else dto.is_homework
        if dto.is_homework is not None:
            changes['is_homework'] = dto.is_homework
        if not homework and card.get('is_homework'):
            # Карточка перестала быть заданием: срок и отметка ученика больше не нужны.
            changes.update(due_date=None, done_at=None, done_note=None)
        elif homework:
            if dto.due_date is not None:
                changes['due_date'] = date.fromisoformat(dto.due_date) if dto.due_date else None
            if dto.reset_done:
                changes.update(done_at=None, done_note=None)
        if changes:
            changes['updated_at'] = _now()
            sets = ', '.join(f'{k} = :{k}' for k in changes)
            rows = await self._db.query(
                f'UPDATE roadmap_cards SET {sets} WHERE id = :id AND tutor_user_id = :t RETURNING id',
                {**changes, 'id': dto.card_id, 't': dto.me_id}, channel='write')
            if not rows:
                raise NotFoundError('Карточка не найдена')
            due = changes['due_date'] if 'due_date' in changes else card.get('due_date')
            if homework and not card.get('is_homework'):
                await _notify_homework(self._db, dto.me_id, student, 'homework_assigned', due)
            elif homework and dto.reset_done and card.get('done_at'):
                await _notify_homework(self._db, dto.me_id, student, 'homework_returned', due)
        return await _card(self._db, dto.me_id, student, dto.card_id)


@register_scenario('roadmap.delete_card', dto=CardDTO, response=Deleted)
class DeleteCard(BaseScenario):
    """Удалить карточку. Карточка урока после удаления сама не появится снова."""
    async def execute(self, dto):
        card = await _own_card(self._db, dto.me_id, dto.card_id)
        await _writable(self._db, dto.me_id, card['student_user_id'])
        rows = await self._db.query('DELETE FROM roadmap_cards WHERE id = :id AND tutor_user_id = :t RETURNING id',
                                    {'id': dto.card_id, 't': dto.me_id}, channel='write')
        if not rows:
            raise NotFoundError('Карточка не найдена')
        return Deleted(id=dto.card_id)


@register_scenario('roadmap.reorder', dto=ReorderDTO, response=Reordered)
class Reorder(BaseScenario):
    """Новый порядок цепочки: передаётся весь список карточек карты."""
    async def execute(self, dto):
        await _writable(self._db, dto.me_id, dto.student_user_id)
        if len(dto.card_ids) != len(set(dto.card_ids)):
            raise ValidationError('Карточки в порядке повторяются')
        current = await self._db.query(
            'SELECT id FROM roadmap_cards WHERE tutor_user_id = :t AND student_user_id = :s',
            {'t': dto.me_id, 's': dto.student_user_id})
        if {r['id'] for r in current} != set(dto.card_ids):
            raise ConflictError('Карта изменилась — обновите страницу и повторите')
        if not dto.card_ids:
            return Reordered(card_ids=[])
        await self._db.query(
            'UPDATE roadmap_cards c SET position = o.ord FROM unnest(CAST(:ids AS integer[])) '
            'WITH ORDINALITY AS o(id, ord) WHERE c.id = o.id AND c.tutor_user_id = :t AND c.student_user_id = :s '
            'RETURNING c.id', {'ids': dto.card_ids, 't': dto.me_id, 's': dto.student_user_id}, channel='write')
        return Reordered(card_ids=dto.card_ids)


# ---------- домашние задания: отметка ученика и список ----------

async def _student_homework_card(db, me_id: int, card_id: int) -> dict:
    rows = await db.query('SELECT * FROM roadmap_cards WHERE id = :id AND student_user_id = :s',
                          {'id': card_id, 's': me_id})
    if not rows:
        raise NotFoundError('Карточка не найдена')
    card = rows[0]
    if not card.get('is_homework'):
        raise ValidationError('Эта карточка не домашнее задание')
    if await _link_status(db, card['tutor_user_id'], me_id) != 'ACTIVE':
        raise ForbiddenError('Связи с репетитором нет — отметки недоступны')
    return card


@register_scenario('roadmap.homework_done', dto=DoneDTO, response=Card)
class HomeworkDone(BaseScenario):
    """Ученик отмечает задание выполненным (повтор обновляет комментарий); репетитор получает уведомление."""
    async def execute(self, dto):
        card = await _student_homework_card(self._db, dto.me_id, dto.card_id)
        first = card.get('done_at') is None
        rows = await self._db.query(
            'UPDATE roadmap_cards SET done_at = COALESCE(done_at, :now), done_note = :note '
            'WHERE id = :id AND student_user_id = :s AND is_homework RETURNING id',
            {'now': _now(), 'note': dto.note or None, 'id': dto.card_id, 's': dto.me_id}, channel='write')
        if not rows:
            raise NotFoundError('Карточка не найдена')
        if first:
            student = await _person(self._db, dto.me_id)
            await notify_user(self._db, card['tutor_user_id'], 'homework_done',
                              f'{student.name} отметил(а) домашнее задание выполненным')
        return await _card(self._db, card['tutor_user_id'], dto.me_id, dto.card_id)


@register_scenario('roadmap.homework_undo', dto=CardDTO, response=Card)
class HomeworkUndo(BaseScenario):
    """Ученик снимает свою отметку «выполнил»."""
    async def execute(self, dto):
        card = await _student_homework_card(self._db, dto.me_id, dto.card_id)
        await self._db.query(
            'UPDATE roadmap_cards SET done_at = NULL, done_note = NULL '
            'WHERE id = :id AND student_user_id = :s RETURNING id',
            {'id': dto.card_id, 's': dto.me_id}, channel='write')
        return await _card(self._db, card['tutor_user_id'], dto.me_id, dto.card_id)


@register_scenario('roadmap.student_homework', dto=MeDTO, response=HomeworkList)
class StudentHomework(BaseScenario):
    """Задания ученика у всех репетиторов: невыполненные по сроку (без срока — в конце), затем выполненные."""
    async def execute(self, dto):
        rows = await self._db.query(
            CARDS_SQL + 'WHERE c.student_user_id = :s AND c.is_homework '
            'ORDER BY (c.done_at IS NOT NULL), c.due_date NULLS LAST, c.created_at, c.id LIMIT :lim',
            {'s': dto.me_id, 'lim': MAX_CARDS})
        if not rows:
            return HomeworkList(items=[])
        cards = {c.id: c for c in await _build_cards(self._db, rows, dto.me_id)}
        tutor_ids = sorted({r['tutor_user_id'] for r in rows})
        users = await self._db.query('SELECT id, full_name, avatar_url FROM users WHERE id = ANY(:ids)',
                                     {'ids': tutor_ids})
        people = {u['id']: Person(user_id=u['id'], name=u['full_name'], avatar=u.get('avatar_url')) for u in users}
        links = await self._db.query(
            'SELECT t.user_id AS tutor_uid, c.status FROM configurations c JOIN tutors t ON t.id = c.tutor_id '
            'JOIN students s ON s.id = c.student_id WHERE s.user_id = :me', {'me': dto.me_id})
        linked = {r['tutor_uid'] for r in links if (r['status'] or 'ACTIVE') == 'ACTIVE'}
        return HomeworkList(items=[
            HomeworkItem(tutor=people[r['tutor_user_id']], linked=r['tutor_user_id'] in linked, card=cards[r['id']])
            for r in rows if r['tutor_user_id'] in people])
