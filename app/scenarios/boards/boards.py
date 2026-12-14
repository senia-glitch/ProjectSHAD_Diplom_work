"""Артефакт «доска»: правила данных, код входа и хранение снимков доски в PostgreSQL.

Живая доска находится в памяти процесса (app/realtime/hub.py); БД хранит её снимок,
который автосохранение перезаписывает целиком.
"""
import base64
import hashlib
import hmac
import math
import os
import re
import secrets
from datetime import datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator
from core import BaseScenario, ConflictError, NotFoundError, ValidationError, register_scenario

from app.utils.clock import to_local, utc_now
from app.utils.images import ImageError, sniff_image
from app.utils.notifications import user_offset
from app.utils.participants import is_cancelled_row

BOARD_ID_PATTERN = r'^[A-Za-z0-9_-]{16,40}$'
KEY_PATTERN = r'^[A-Za-z0-9_-]{8,40}$'
COORD_LIMIT = 1_000_000
Tool = Literal['pen', 'eraser', 'line', 'rect', 'ellipse', 'image', 'text']
BOX_TOOLS = ('image', 'text')   # объекты-рамки: pts — левый верхний и правый нижний углы
TEXT_MAX_CHARS = 2000
OPS_MAX_IDS = 2000              # объектов в одной правке выделения (клиент делит большие на части)

# ---------------------------------------------------------------- код входа

CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # без похожих 0/O, 1/I
GENERATED_CODE_LENGTH = 8                           # 32^8 = 2^40 вариантов
CUSTOM_CODE_MIN = 6                                 # код один на всю систему: короткие легко перебрать
_CODE_RE = re.compile(r'^\w{%d,32}$' % CUSTOM_CODE_MIN)


def normalize_code(value: str) -> str:
    """Код не зависит от регистра, пробелов и дефисов: «k7mp-2qxr» = «K7MP2QXR»."""
    return re.sub(r'[\s\-]+', '', value or '').upper()


def generate_code() -> str:
    return ''.join(secrets.choice(CODE_ALPHABET) for _ in range(GENERATED_CODE_LENGTH))


def _code_secret() -> bytes:
    from core.utils import security
    secret = os.getenv('BOARD_CODE_SECRET') or os.getenv('CORE_JWT_SECRET') or security.JWT_SECRET or ''
    if len(secret) < 16 or secret == '__GENERATE__':
        raise RuntimeError('BOARD_CODE_SECRET (или CORE_JWT_SECRET) должен быть задан: не короче 16 символов')
    return secret.encode()


def code_lookup(code: str) -> str:
    """
    Ключ поиска доски по коду: HMAC-SHA256 с секретом сервера. Код в БД не хранится,
    но по ключу доска находится одним запросом, а уникальный индекс гарантирует, что
    один код ведёт ровно на одну доску. Смена секрета делает все коды недействительными.
    """
    return hmac.new(_code_secret(), normalize_code(code).encode(), hashlib.sha256).hexdigest()


def user_key(user_id: int) -> str:
    """Ключ участника доски для пользователя платформы: один на все устройства, не угадывается без секрета."""
    digest = hmac.new(_code_secret(), f'board-user:{int(user_id)}'.encode(), hashlib.sha256).digest()
    return 'u' + base64.urlsafe_b64encode(digest).decode().rstrip('=')[:31]


def author_tag(author: str) -> str:
    """Открытая метка автора: свои штрихи и сообщения узнаются, секретный ключ не раскрывается."""
    return hashlib.sha256(author.encode()).hexdigest()[:12]


# ---------------------------------------------------------------- штрихи и файл доски

def clean_board_text(value: str) -> str:
    """Надпись на доске: печатные символы и переводы строк, без пустых краёв."""
    lines = value.replace('\r\n', '\n').replace('\r', '\n').replace('\t', '    ').split('\n')
    return '\n'.join(''.join(ch for ch in line if ch.isprintable()).rstrip() for line in lines).strip('\n')


class StrokeData(BaseModel):
    """Объект доски без ключа. pts — плоский список [x0, y0, x1, y1, ...].
    Картинка (tool = image) и надпись (tool = text) — рамки: pts — левый верхний и правый нижний углы,
    image — ключ файла доски, text — надпись (вписывается в рамку). opacity — непрозрачность, %."""
    tool: Tool
    color: str = Field(pattern=r'^#[0-9a-fA-F]{6}$')
    width: int = Field(ge=1, le=500)  # единый размер инструмента: ползунок 1–500
    pts: list[float] = Field(min_length=2, max_length=8000)
    image: str | None = Field(default=None, pattern=KEY_PATTERN)
    opacity: int = Field(default=100, ge=5, le=100)
    text: str | None = Field(default=None, max_length=TEXT_MAX_CHARS * 2)

    @field_validator('pts')
    @classmethod
    def check_points(cls, value):
        if len(value) % 2:
            raise ValueError('pts must contain x,y pairs')
        if not all(math.isfinite(v) and abs(v) <= COORD_LIMIT for v in value):
            raise ValueError('coordinates out of range')
        return [round(v, 1) for v in value]

    @field_validator('color')
    @classmethod
    def lower_color(cls, value):
        return value.lower()

    @model_validator(mode='after')
    def check_kind(self):
        if self.tool in BOX_TOOLS:
            p = self.pts
            if len(p) != 4 or p[2] <= p[0] or p[3] <= p[1]:
                raise ValueError(f'{self.tool} needs pts [x0, y0, x1, y1] with x1 > x0 and y1 > y0')
        if self.tool == 'image':
            if not self.image:
                raise ValueError('image key required')
        elif self.image is not None:
            raise ValueError('image key is allowed only for tool=image')
        if self.tool == 'text':
            self.text = clean_board_text(self.text or '')
            if not self.text:
                raise ValueError('text required')
            if len(self.text) > TEXT_MAX_CHARS:
                raise ValueError(f'Надпись длиннее {TEXT_MAX_CHARS} символов')
        elif self.text is not None:
            raise ValueError('text is allowed only for tool=text')
        return self


class StrokeDTO(StrokeData):
    """Законченный штрих с ключом, который назначает клиент."""
    id: str = Field(pattern=KEY_PATTERN)


# ---------------------------------------------------------------- правки выделенных объектов
# Правит любой участник доски (как и очистка): доска общая, создатель может исключить участника.

ObjectKey = Annotated[str, Field(pattern=KEY_PATTERN)]


class TransformOp(BaseModel):
    """Перемещение и масштаб: x' = x * sx + tx, y' = y * sy + ty (без отражения)."""
    ids: list[ObjectKey] = Field(min_length=1, max_length=OPS_MAX_IDS)
    sx: float = Field(gt=0.001, le=1000)
    sy: float = Field(gt=0.001, le=1000)
    tx: float = Field(ge=-COORD_LIMIT, le=COORD_LIMIT)
    ty: float = Field(ge=-COORD_LIMIT, le=COORD_LIMIT)
    op: str = Field(default='', max_length=40)


class StyleItem(BaseModel):
    """Новый вид объекта: только переданные поля. text и pts — правка надписи (рамка под новый текст)."""
    id: ObjectKey
    opacity: int | None = Field(default=None, ge=5, le=100)
    color: str | None = Field(default=None, pattern=r'^#[0-9a-fA-F]{6}$')
    width: int | None = Field(default=None, ge=1, le=500)
    text: str | None = Field(default=None, max_length=TEXT_MAX_CHARS * 2)
    pts: list[float] | None = Field(default=None, min_length=4, max_length=4)

    @model_validator(mode='after')
    def check(self):
        if self.color is not None:
            self.color = self.color.lower()
        if (self.text is None) != (self.pts is None):
            raise ValueError('text and pts go together')
        if self.text is not None:
            self.text = clean_board_text(self.text)
            if not self.text or len(self.text) > TEXT_MAX_CHARS:
                raise ValueError('bad text')
            p = self.pts
            if not all(math.isfinite(v) and abs(v) <= COORD_LIMIT for v in p) or p[2] <= p[0] or p[3] <= p[1]:
                raise ValueError('bad text box')
            self.pts = [round(v, 1) for v in p]
        return self


class StyleOp(BaseModel):
    items: list[StyleItem] = Field(min_length=1, max_length=OPS_MAX_IDS)


class IdsOp(BaseModel):
    """Удаление или перенос на передний (front) / задний (back) план.
    restore — отмена переноса: каждый объект встаёт сразу за прежним соседом снизу (after; None — в самый низ)."""
    ids: list[ObjectKey] = Field(min_length=1, max_length=OPS_MAX_IDS)
    to: Literal['front', 'back', 'restore'] | None = None
    after: list[ObjectKey | None] | None = Field(default=None, max_length=OPS_MAX_IDS)

    @model_validator(mode='after')
    def check_restore(self):
        if self.to == 'restore' and (self.after is None or len(self.after) != len(self.ids)):
            raise ValueError('after: по одному соседу на объект')
        return self


class BoardFile(BaseModel):
    """Файл доски .doska.json: читается человеком и загружается обратно в любую доску. Чата в нём нет."""
    format: Literal['doska'] = 'doska'
    version: Literal[1] = 1
    title: str = Field(default='', max_length=120)
    exported_at: datetime | None = None
    strokes: list[StrokeData] = Field(default_factory=list)
    # Картинки доски: ключ -> data:URL (base64). Без них элементы-картинки из файла не загружаются.
    images: dict[str, str] = Field(default_factory=dict, max_length=1000)

    @field_validator('images')
    @classmethod
    def check_image_keys(cls, value):
        if not all(re.match(KEY_PATTERN, k) for k in value):
            raise ValueError('bad image key')
        return value

    @field_validator('title')
    @classmethod
    def strip_title(cls, value):
        return ' '.join(value.split())


# ---------------------------------------------------------------- чат

CHAT_MAX_CHARS = 1000


def clean_chat_text(value: str) -> str:
    lines = value.replace('\r\n', '\n').replace('\r', '\n').replace('\t', ' ').split('\n')
    text = '\n'.join(''.join(ch for ch in line if ch.isprintable()).rstrip() for line in lines).strip()
    return re.sub(r'\n{3,}', '\n\n', text)


class ChatTextDTO(BaseModel):
    text: str = Field(max_length=CHAT_MAX_CHARS * 2)

    @field_validator('text')
    @classmethod
    def clean_text(cls, value):
        value = clean_chat_text(value)
        if not value:
            raise ValueError('empty message')
        if len(value) > CHAT_MAX_CHARS:
            raise ValueError('message too long')
        return value


# ---------------------------------------------------------------- хранение

def checked_code(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = normalize_code(value)
    if not _CODE_RE.match(value):
        raise ValueError(f'Код: от {CUSTOM_CODE_MIN} до 32 букв или цифр')
    return value


class StoredStroke(BaseModel):
    """Штрих в снимке. pts хранится готовой JSON-строкой: без разбора в числа в памяти сервера."""
    key: str
    author: str
    tool: str
    color: str
    width: int
    pts_json: str
    image: str | None = None
    opacity: int = 100
    text: str | None = None


class StoredChat(BaseModel):
    author: str
    name: str
    color: str
    text: str
    at: datetime


class CreateBoardDTO(BaseModel):
    title: str = Field(default='', max_length=120)
    owner_id: int = Field(gt=0)
    author: str = Field(pattern=KEY_PATTERN)
    code: str | None = Field(default=None, max_length=64)

    @field_validator('title')
    @classmethod
    def strip_title(cls, value):
        return ' '.join(value.split())

    @field_validator('code')
    @classmethod
    def check_code(cls, value):
        return checked_code(value)


class BoardCreated(BaseModel):
    id: str
    title: str
    code: str
    created_at: datetime


class BoardIdDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)


class AdmitDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    author: str = Field(pattern=KEY_PATTERN)
    code: str = Field(default='', max_length=64)
    # Пользователь платформы: доска, прикреплённая к его текущему уроку, открывается без кода.
    user_id: int | None = None


class BoardAdmit(BaseModel):
    """Решение о входе: по коду, как участник, уже входивший раньше, как создатель или по уроку."""
    found: bool
    granted: bool = False
    # Доска урока: кода нет, вход только репетитору урока и записанным ученикам.
    lesson_only: bool = False
    via: Literal['code', 'member', 'creator', 'lesson', ''] = ''
    banned: bool = False
    # Только просмотр: видит доску, но ничего не меняет (личный запрет или «Редактирую только я»).
    readonly: bool = False
    # Личный запрет участника (без режима доски): с ним участник входит в комнату.
    member_readonly: bool = False
    code_tried: bool = False
    title: str = ''
    creator_key: str | None = None


class CodeDTO(BaseModel):
    code: str = Field(max_length=64)


class ResolvedBoard(BaseModel):
    found: bool
    id: str = ''
    title: str = ''


class SetCodeDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    code: str | None = Field(default=None, max_length=64)

    @field_validator('code')
    @classmethod
    def check_code(cls, value):
        return checked_code(value)


class NewCode(BaseModel):
    code: str


class BanDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    author: str = Field(pattern=KEY_PATTERN)


class ReadonlyDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    author: str = Field(pattern=KEY_PATTERN)
    readonly: bool


class MemberSeenDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    author: str = Field(pattern=KEY_PATTERN)
    user_id: int = Field(gt=0)


class BoardMemberInfo(BaseModel):
    author: str
    name: str = ''
    readonly: bool = False
    last_seen_at: datetime | None = None


class BoardMemberList(BaseModel):
    items: list[BoardMemberInfo]


class BoardModeDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    edit_lock: bool | None = None
    new_readonly: bool | None = None


class BoardMode(BaseModel):
    edit_lock: bool = False
    new_readonly: bool = False


class BoardSnapshot(BaseModel):
    id: str
    title: str
    creator_key: str | None
    lesson_id: int | None = None
    edit_lock: bool = False
    new_readonly: bool = False
    saved_at: datetime | None
    strokes: list[StoredStroke]
    chat: list[StoredChat]


class SaveBoardDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    strokes: list[StoredStroke]
    chat: list[StoredChat]


class SaveResult(BaseModel):
    saved_at: datetime


class TouchDTO(BaseModel):
    board_ids: list[str] = Field(max_length=100000)


class CleanupDTO(BaseModel):
    days: int = Field(ge=1, le=3650)


class CountResponse(BaseModel):
    count: int


def _stroke_arrays(strokes: list[StoredStroke]) -> dict:
    return {'keys': [s.key for s in strokes], 'authors': [s.author for s in strokes],
            'tools': [s.tool for s in strokes], 'colors': [s.color for s in strokes],
            'widths': [s.width for s in strokes], 'points': [s.pts_json for s in strokes],
            'images': [s.image for s in strokes], 'opacities': [s.opacity for s in strokes],
            'texts': [s.text for s in strokes]}


_INSERT_STROKES = (
    'INSERT INTO board_strokes (board_id, stroke_key, author_key, tool, color, width, points, image, opacity, text) '
    'SELECT {board}, u.k, u.a, u.t, u.c, u.w, u.p, u.i, u.o, u.x '
    'FROM unnest(CAST(:keys AS varchar[]), CAST(:authors AS varchar[]), CAST(:tools AS varchar[]), '
    'CAST(:colors AS varchar[]), CAST(:widths AS smallint[]), CAST(:points AS text[]), '
    'CAST(:images AS varchar[]), CAST(:opacities AS smallint[]), CAST(:texts AS text[])) '
    'WITH ORDINALITY AS u(k, a, t, c, w, p, i, o, x, n) ORDER BY u.n')


CODE_TAKEN = 'Такой код уже используется: выберите другой'


async def _with_unique_code(custom: str | None, attempt):
    """attempt(code, lookup) -> строки или []; пустой результат — код занят (уникальный индекс)."""
    for _ in range(1 if custom else 5):
        code = custom or generate_code()
        rows = await attempt(code, code_lookup(code))
        if rows:
            return code, rows
    raise ConflictError(CODE_TAKEN if custom else 'Не удалось подобрать свободный код, повторите')


@register_scenario('boards.create', dto=CreateBoardDTO, response=BoardCreated)
class CreateBoard(BaseScenario):
    async def execute(self, dto):
        board_id = secrets.token_urlsafe(16)

        async def attempt(code, lookup):
            return await self._db.query(
                'INSERT INTO boards (id, owner_id, title, code_lookup, creator_key) '
                'VALUES (:id, :owner, :title, :lookup, :creator) '
                'ON CONFLICT (code_lookup) DO NOTHING RETURNING id, title, created_at',
                {'id': board_id, 'owner': dto.owner_id, 'title': dto.title or 'Доска', 'lookup': lookup,
                 'creator': dto.author}, channel='write')
        code, rows = await _with_unique_code(dto.code, attempt)
        return BoardCreated(code=code, **rows[0])


@register_scenario('boards.resolve', dto=CodeDTO, response=ResolvedBoard)
class ResolveBoard(BaseScenario):
    """Вход только по коду: код однозначно указывает на доску."""
    async def execute(self, dto):
        if not normalize_code(dto.code):
            return ResolvedBoard(found=False)
        rows = await self._db.query('SELECT id, title FROM boards WHERE code_lookup = :lookup',
                                    {'lookup': code_lookup(dto.code)})
        return ResolvedBoard(found=True, **rows[0]) if rows else ResolvedBoard(found=False)


async def _lesson_member(db, lesson_id: int, user_id: int) -> bool:
    """Репетитор урока или записанный на него ученик (запись не отменена)."""
    rows = await db.query(
        'SELECT t.user_id AS tutor_user_id FROM lessons l JOIN tutors t ON t.id = l.tutor_id WHERE l.id = :lid',
        {'lid': lesson_id})
    if not rows:
        return False
    if rows[0]['tutor_user_id'] == user_id:
        return True
    participants = await db.query(
        'SELECT lp.participant_settings FROM lesson_participants lp JOIN students s ON s.id = lp.student_id '
        'WHERE lp.lesson_id = :lid AND s.user_id = :uid', {'lid': lesson_id, 'uid': user_id})
    return any(not is_cancelled_row(p) for p in participants)


class LessonBoardDTO(BaseModel):
    lesson_id: int = Field(gt=0)
    user_id: int = Field(gt=0)


class LessonBoardRef(BaseModel):
    id: str
    title: str


@register_scenario('boards.lesson_board', dto=LessonBoardDTO, response=LessonBoardRef)
class LessonBoard(BaseScenario):
    """Доска урока: создаётся при первом открытии, дальше — та же. Создатель — репетитор урока."""
    async def execute(self, dto):
        lessons = await self._db.query(
            'SELECT l.id, l.start_time, t.user_id AS tutor_user_id FROM lessons l '
            'JOIN tutors t ON t.id = l.tutor_id WHERE l.id = :lid', {'lid': dto.lesson_id})
        if not lessons or not await _lesson_member(self._db, dto.lesson_id, dto.user_id):
            raise NotFoundError('Урок не найден')
        existing = await self._db.query('SELECT id, title FROM boards WHERE lesson_id = :lid', {'lid': dto.lesson_id})
        if existing:
            return LessonBoardRef(**existing[0])
        lesson = lessons[0]
        start = lesson['start_time']
        if hasattr(start, 'strftime'):
            # Время урока хранится в UTC; в названии — дата и время в поясе репетитора.
            local = to_local(start, await user_offset(self._db, lesson['tutor_user_id']))
            title = f'Урок {local:%d.%m.%Y %H:%M}'
        else:
            title = 'Доска урока'
        await self._db.query(
            'INSERT INTO boards (id, owner_id, title, creator_key, lesson_id) '
            'VALUES (:id, :owner, :title, :creator, :lid) ON CONFLICT (lesson_id) DO NOTHING',
            {'id': secrets.token_urlsafe(16), 'owner': lesson['tutor_user_id'], 'title': title,
             'creator': user_key(lesson['tutor_user_id']), 'lid': dto.lesson_id}, channel='write')
        rows = await self._db.query('SELECT id, title FROM boards WHERE lesson_id = :lid', {'lid': dto.lesson_id})
        return LessonBoardRef(**rows[0])


# Доска урока открывается без кода с этого запаса до начала и до этого времени после конца.
LESSON_ACCESS_BEFORE = timedelta(minutes=30)
LESSON_ACCESS_AFTER = timedelta(minutes=60)


async def _lesson_access(db, board_id: str, user_id: int) -> bool:
    """Доска прикреплена к уроку её владельца (ссылкой урока), урок идёт или скоро начнётся,
    а пользователь — репетитор урока или записанный (не отменивший запись) ученик."""
    now = utc_now()
    rows = await db.query(
        'SELECT l.id, t.user_id AS tutor_user_id FROM lessons l JOIN tutors t ON t.id = l.tutor_id '
        'JOIN boards b ON b.id = :bid AND b.owner_id = t.user_id '
        'WHERE strpos(CAST(l.lesson_links AS text), :needle) > 0 '
        "AND (l.status IS NULL OR l.status NOT IN ('CANCELLED', 'REJECTED', 'NO_SHOW')) "
        'AND l.start_time <= :latest_start AND l.end_time >= :earliest_end',
        {'bid': board_id, 'needle': f'/boards/{board_id}"', 'latest_start': now + LESSON_ACCESS_BEFORE,
         'earliest_end': now - LESSON_ACCESS_AFTER})
    for lesson in rows:
        if lesson['tutor_user_id'] == user_id:
            return True
        participants = await db.query(
            'SELECT lp.participant_settings FROM lesson_participants lp JOIN students s ON s.id = lp.student_id '
            'WHERE lp.lesson_id = :lid AND s.user_id = :uid', {'lid': lesson['id'], 'uid': user_id})
        if any(not is_cancelled_row(p) for p in participants):
            return True
    return False


@register_scenario('boards.admit', dto=AdmitDTO, response=BoardAdmit)
class AdmitToBoard(BaseScenario):
    async def execute(self, dto):
        rows = await self._db.query(
            'SELECT b.title, b.code_lookup, b.creator_key, b.lesson_id, b.edit_lock, b.new_readonly, '
            'm.banned, m.readonly FROM boards b '
            'LEFT JOIN board_members m ON m.board_id = b.id AND m.author_key = :author WHERE b.id = :id',
            {'id': dto.board_id, 'author': dto.author})
        # Доска без кода и без урока — из версии до кодов: войти на неё нельзя, для клиента её нет.
        if not rows or (rows[0]['code_lookup'] is None and rows[0]['lesson_id'] is None):
            return BoardAdmit(found=False)
        row = rows[0]
        info = {'found': True, 'title': row['title'], 'creator_key': row['creator_key']}
        if row['banned']:
            return BoardAdmit(banned=True, **info)
        if row['creator_key'] == dto.author:
            return BoardAdmit(granted=True, via='creator', **info)
        # Записи участника ещё нет (первый вход) — действует правило доски для новых участников.
        own = bool(row.get('new_readonly') if row.get('readonly') is None else row['readonly'])
        info.update(member_readonly=own, readonly=own or bool(row.get('edit_lock')))
        new_member = {'id': dto.board_id, 'author': dto.author, 'readonly': bool(row.get('new_readonly'))}
        if row['lesson_id'] is not None:
            # Доска урока: право входа проверяется по уроку каждый раз (запись могли отменить).
            if dto.user_id and await _lesson_member(self._db, row['lesson_id'], dto.user_id):
                return BoardAdmit(granted=True, via='lesson', **info)
            return BoardAdmit(lesson_only=True, **info)
        if row['banned'] is False:  # запись участника есть и он не исключён
            return BoardAdmit(granted=True, via='member', **info)
        if dto.user_id and await _lesson_access(self._db, dto.board_id, dto.user_id):
            await self._db.query(
                'INSERT INTO board_members (board_id, author_key, readonly) VALUES (:id, :author, :readonly) '
                'ON CONFLICT (board_id, author_key) DO NOTHING', new_member, channel='write')
            return BoardAdmit(granted=True, via='lesson', **info)
        tried = bool(normalize_code(dto.code))
        if tried and hmac.compare_digest(code_lookup(dto.code), row['code_lookup']):
            await self._db.query(
                'INSERT INTO board_members (board_id, author_key, readonly) VALUES (:id, :author, :readonly) '
                'ON CONFLICT (board_id, author_key) DO NOTHING', new_member, channel='write')
            return BoardAdmit(granted=True, via='code', code_tried=True, **info)
        return BoardAdmit(code_tried=tried, **info)


@register_scenario('boards.set_code', dto=SetCodeDTO, response=NewCode)
class SetBoardCode(BaseScenario):
    """Новый код доски (свой или сгенерированный). Старый код сразу перестаёт действовать."""
    async def execute(self, dto):
        async def attempt(code, lookup):
            return await self._db.query(
                'UPDATE boards SET code_lookup = :lookup WHERE id = :id AND lesson_id IS NULL '
                'AND NOT EXISTS (SELECT 1 FROM boards WHERE code_lookup = :lookup) RETURNING id',
                {'id': dto.board_id, 'lookup': lookup}, channel='write')
        code, _ = await _with_unique_code(dto.code, attempt)
        return NewCode(code=code)


@register_scenario('boards.ban', dto=BanDTO, response=CountResponse)
class BanMember(BaseScenario):
    """Исключённый участник не входит на доску ни по старому, ни по новому коду."""
    async def execute(self, dto):
        rows = await self._db.query(
            'INSERT INTO board_members (board_id, author_key, banned) VALUES (:id, :author, true) '
            'ON CONFLICT (board_id, author_key) DO UPDATE SET banned = true RETURNING 1',
            {'id': dto.board_id, 'author': dto.author}, channel='write')
        return CountResponse(count=len(rows))


@register_scenario('boards.set_readonly', dto=ReadonlyDTO, response=CountResponse)
class SetMemberReadonly(BaseScenario):
    """Только просмотр для участника (или снятие запрета). Действует при каждом следующем входе."""
    async def execute(self, dto):
        rows = await self._db.query(
            'INSERT INTO board_members (board_id, author_key, readonly) VALUES (:id, :author, :readonly) '
            'ON CONFLICT (board_id, author_key) DO UPDATE SET readonly = EXCLUDED.readonly RETURNING 1',
            {'id': dto.board_id, 'author': dto.author, 'readonly': dto.readonly}, channel='write')
        return CountResponse(count=len(rows))


@register_scenario('boards.member_seen', dto=MemberSeenDTO, response=CountResponse)
class MemberSeen(BaseScenario):
    """Вход участника в комнату: кто он (имя в списке у создателя) и когда был. Участник урока
    попадает в список при первом входе — с правилом доски для новых участников."""
    async def execute(self, dto):
        rows = await self._db.query(
            'INSERT INTO board_members (board_id, author_key, user_id, last_seen_at, readonly) '
            'SELECT b.id, CAST(:author AS varchar), CAST(:uid AS integer), now(), b.new_readonly '
            'FROM boards b WHERE b.id = CAST(:id AS varchar) '
            'ON CONFLICT (board_id, author_key) DO UPDATE SET user_id = EXCLUDED.user_id, last_seen_at = now() '
            'RETURNING 1', {'id': dto.board_id, 'author': dto.author, 'uid': dto.user_id}, channel='write')
        return CountResponse(count=len(rows))


@register_scenario('boards.members', dto=BoardIdDTO, response=BoardMemberList)
class ListBoardMembers(BaseScenario):
    """Участники доски для её создателя: и те, кто сейчас не в сети (исключённые не показываются)."""
    async def execute(self, dto):
        rows = await self._db.query(
            "SELECT m.author_key AS author, COALESCE(u.full_name, '') AS name, m.readonly, m.last_seen_at "
            'FROM board_members m JOIN boards b ON b.id = m.board_id LEFT JOIN users u ON u.id = m.user_id '
            'WHERE m.board_id = :id AND NOT m.banned AND m.author_key IS DISTINCT FROM b.creator_key '
            'ORDER BY m.last_seen_at DESC NULLS LAST, m.joined_at DESC', {'id': dto.board_id})
        return BoardMemberList(items=[BoardMemberInfo(**r) for r in rows])


@register_scenario('boards.set_mode', dto=BoardModeDTO, response=BoardMode)
class SetBoardMode(BaseScenario):
    """Режимы доски: «Редактирую только я» и «Новые участники — только просмотр»."""
    async def execute(self, dto):
        rows = await self._db.query(
            'UPDATE boards SET edit_lock = COALESCE(CAST(:lock AS boolean), edit_lock), '
            'new_readonly = COALESCE(CAST(:newro AS boolean), new_readonly) WHERE id = :id '
            'RETURNING edit_lock, new_readonly',
            {'id': dto.board_id, 'lock': dto.edit_lock, 'newro': dto.new_readonly}, channel='write')
        if not rows:
            raise NotFoundError('Доска не найдена')
        return BoardMode(**rows[0])


@register_scenario('boards.load', dto=BoardIdDTO, response=BoardSnapshot)
class LoadBoard(BaseScenario):
    async def execute(self, dto):
        boards = await self._db.query(
            'UPDATE boards SET last_active_at = now() WHERE id = :id '
            'RETURNING id, title, creator_key, saved_at, lesson_id, edit_lock, new_readonly', {'id': dto.board_id},
            channel='write')
        if not boards:
            raise NotFoundError('Доска не найдена')
        strokes = await self._db.query(
            'SELECT stroke_key, author_key, tool, color, width, points, image, opacity, text FROM board_strokes '
            'WHERE board_id = :id ORDER BY id', {'id': dto.board_id})
        chat = await self._db.query(
            'SELECT author_key, name, color, text, created_at FROM board_chat_messages '
            'WHERE board_id = :id ORDER BY id', {'id': dto.board_id})
        return BoardSnapshot(
            **boards[0],
            strokes=[StoredStroke(key=r['stroke_key'], author=r['author_key'], tool=r['tool'], color=r['color'],
                                  width=r['width'], pts_json=r['points'], image=r.get('image'),
                                  opacity=r.get('opacity') or 100, text=r.get('text'))
                     for r in strokes],
            chat=[StoredChat(author=r['author_key'], name=r['name'], color=r['color'], text=r['text'],
                             at=r['created_at']) for r in chat])


@register_scenario('boards.save', dto=SaveBoardDTO, response=SaveResult)
class SaveBoard(BaseScenario):
    async def execute(self, dto):
        params = {'board': dto.board_id, **_stroke_arrays(dto.strokes),
                  'c_authors': [m.author for m in dto.chat], 'c_names': [m.name for m in dto.chat],
                  'c_colors': [m.color for m in dto.chat], 'c_texts': [m.text for m in dto.chat],
                  'c_at': [m.at for m in dto.chat]}
        board = 'CAST(:board AS varchar)'
        # Снимок заменяется атомарно одним выражением: при сбое в БД остаётся предыдущий.
        rows = await self._db.query(
            f'WITH ds AS (DELETE FROM board_strokes WHERE board_id = {board}), '
            'ins AS (' + _INSERT_STROKES.format(board=board) + '), '
            f'dc AS (DELETE FROM board_chat_messages WHERE board_id = {board}), '
            'ic AS (INSERT INTO board_chat_messages (board_id, author_key, name, color, text, created_at) '
            f'SELECT {board}, u.a, u.nm, u.c, u.t, u.at '
            'FROM unnest(CAST(:c_authors AS varchar[]), CAST(:c_names AS varchar[]), CAST(:c_colors AS varchar[]), '
            'CAST(:c_texts AS text[]), CAST(:c_at AS timestamptz[])) WITH ORDINALITY AS u(a, nm, c, t, at, n) '
            'ORDER BY u.n) '
            f'UPDATE boards SET saved_at = now(), last_active_at = now() WHERE id = {board} RETURNING saved_at',
            params, channel='write')
        if not rows:
            raise NotFoundError('Доска удалена')
        # Файлы картинок, которых на доске больше нет (отменили, очистили доску). Свежие не трогаем:
        # картинку могли только что загрузить и ещё не поставить, или вернуть повтором отменённого.
        await self._db.query(
            'DELETE FROM board_images WHERE board_id = CAST(:board AS varchar) '
            'AND created_at < now() - make_interval(hours => CAST(:hours AS integer)) '
            'AND NOT (image_key = ANY(CAST(:used AS varchar[])))',
            {'board': dto.board_id, 'hours': IMAGE_GRACE_HOURS,
             'used': sorted({s.image for s in dto.strokes if s.image})}, channel='write')
        return SaveResult(saved_at=rows[0]['saved_at'])


@register_scenario('boards.touch', dto=TouchDTO, response=CountResponse)
class TouchBoards(BaseScenario):
    """Открытые доски не считаются заброшенными, даже если на них ничего не меняют."""
    async def execute(self, dto):
        if not dto.board_ids:
            return CountResponse(count=0)
        rows = await self._db.query(
            'WITH u AS (UPDATE boards SET last_active_at = now() WHERE id = ANY(CAST(:ids AS varchar[])) '
            'RETURNING 1) SELECT count(*) AS n FROM u', {'ids': dto.board_ids}, channel='write')
        return CountResponse(count=rows[0]['n'])


@register_scenario('boards.cleanup', dto=CleanupDTO, response=CountResponse)
class CleanupBoards(BaseScenario):
    """Удаляет доски без активности дольше days дней; штрихи и чат удаляются каскадом."""
    async def execute(self, dto):
        rows = await self._db.query(
            'WITH d AS (DELETE FROM boards WHERE last_active_at < now() - make_interval(days => CAST(:days AS int)) '
            'RETURNING 1) SELECT count(*) AS n FROM d', {'days': dto.days}, channel='write')
        return CountResponse(count=rows[0]['n'])


class OwnerDTO(BaseModel):
    owner_id: int = Field(gt=0)


class OwnedBoardDTO(OwnerDTO):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)


class BoardItem(BaseModel):
    id: str
    title: str
    created_at: datetime
    last_active_at: datetime
    saved_at: datetime | None
    stroke_count: int


class BoardList(BaseModel):
    items: list[BoardItem]


class MemberBoardDTO(BaseModel):
    author: str = Field(pattern=KEY_PATTERN)


class JoinedBoard(BaseModel):
    id: str
    title: str
    owner_name: str
    last_active_at: datetime


class JoinedBoardList(BaseModel):
    items: list[JoinedBoard]


class Done(BaseModel):
    ok: bool = True


@register_scenario('boards.list_own', dto=OwnerDTO, response=BoardList)
class ListOwnBoards(BaseScenario):
    """Доски репетитора: на свою доску он входит без кода с любого устройства."""
    async def execute(self, dto):
        rows = await self._db.query(
            'SELECT b.id, b.title, b.created_at, b.last_active_at, b.saved_at, '
            '(SELECT count(*) FROM board_strokes s WHERE s.board_id = b.id) AS stroke_count '
            'FROM boards b WHERE b.owner_id = :owner AND b.lesson_id IS NULL ORDER BY b.last_active_at DESC',
            {'owner': dto.owner_id})
        return BoardList(items=[BoardItem(**r) for r in rows])


@register_scenario('boards.list_joined', dto=MemberBoardDTO, response=JoinedBoardList)
class ListJoinedBoards(BaseScenario):
    """Доски, на которые пользователь уже входил по коду (и не исключён)."""
    async def execute(self, dto):
        rows = await self._db.query(
            'SELECT b.id, b.title, u.full_name AS owner_name, b.last_active_at FROM board_members m '
            'JOIN boards b ON b.id = m.board_id JOIN users u ON u.id = b.owner_id '
            'WHERE m.author_key = :author AND NOT m.banned AND b.code_lookup IS NOT NULL '
            'ORDER BY b.last_active_at DESC', {'author': dto.author})
        return JoinedBoardList(items=[JoinedBoard(**r) for r in rows])


@register_scenario('boards.delete', dto=OwnedBoardDTO, response=Done)
class DeleteBoard(BaseScenario):
    """Удаление своей доски вместе со штрихами, чатом и участниками."""
    async def execute(self, dto):
        rows = await self._db.query('DELETE FROM boards WHERE id = :id AND owner_id = :owner RETURNING id',
                                    {'id': dto.board_id, 'owner': dto.owner_id}, channel='write')
        if not rows:
            raise NotFoundError('Доска не найдена')
        return Done()


class UserRefDTO(BaseModel):
    user_id: int = Field(gt=0)


class UserName(BaseModel):
    found: bool
    name: str = ''


@register_scenario('boards.user_name', dto=UserRefDTO, response=UserName)
class BoardUserName(BaseScenario):
    """Имя участника на доске берётся из профиля, а не от клиента."""
    async def execute(self, dto):
        user = await self._db.read('users', dto.user_id)
        return UserName(found=True, name=user['full_name']) if user else UserName(found=False)


# ---------------------------------------------------------------- картинки

IMAGE_GRACE_HOURS = 24  # неиспользуемый файл картинки живёт сутки: успеть поставить или вернуть отменённое


class StoreImageDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    author: str
    data: bytes
    max_images: int = Field(ge=1)


class StoredImage(BaseModel):
    key: str
    mime: str
    width: int
    height: int


class ImageRefDTO(BaseModel):
    board_id: str = Field(pattern=BOARD_ID_PATTERN)
    key: str = Field(pattern=KEY_PATTERN)


class ImageFile(BaseModel):
    mime: str
    data: bytes


class ImageKeys(BaseModel):
    keys: list[str]


@register_scenario('boards.store_image', dto=StoreImageDTO, response=StoredImage)
class StoreBoardImage(BaseScenario):
    """Картинка проверяется по содержимому (PNG, JPEG, GIF, WebP) и получает новый ключ на этой доске."""
    async def execute(self, dto):
        try:
            mime, width, height = sniff_image(dto.data)
        except ImageError as exc:
            raise ValidationError(str(exc))
        key = secrets.token_urlsafe(15)
        rows = await self._db.query(
            'INSERT INTO board_images (board_id, image_key, author_key, mime, width, height, size, data) '
            'SELECT b.id, CAST(:key AS varchar), CAST(:author AS varchar), CAST(:mime AS varchar), '
            'CAST(:width AS integer), CAST(:height AS integer), CAST(:size AS integer), CAST(:data AS bytea) '
            'FROM boards b WHERE b.id = CAST(:board AS varchar) '
            'AND (SELECT count(*) FROM board_images i WHERE i.board_id = b.id) < CAST(:max AS integer) '
            'RETURNING image_key',
            {'board': dto.board_id, 'key': key, 'author': dto.author, 'mime': mime, 'width': width,
             'height': height, 'size': len(dto.data), 'data': dto.data, 'max': dto.max_images}, channel='write')
        if not rows:
            raise ConflictError('На доске слишком много картинок: удалите лишние или создайте новую доску')
        return StoredImage(key=key, mime=mime, width=width, height=height)


@register_scenario('boards.image', dto=ImageRefDTO, response=ImageFile)
class GetBoardImage(BaseScenario):
    async def execute(self, dto):
        rows = await self._db.query(
            'SELECT mime, data FROM board_images WHERE board_id = :board AND image_key = :key',
            {'board': dto.board_id, 'key': dto.key})
        if not rows:
            raise NotFoundError('Картинка не найдена')
        return ImageFile(mime=rows[0]['mime'], data=bytes(rows[0]['data']))


@register_scenario('boards.image_keys', dto=BoardIdDTO, response=ImageKeys)
class BoardImageKeys(BaseScenario):
    async def execute(self, dto):
        rows = await self._db.query('SELECT image_key FROM board_images WHERE board_id = :board',
                                    {'board': dto.board_id})
        return ImageKeys(keys=[r['image_key'] for r in rows])
