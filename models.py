from typing import Optional, List, Dict, Any
from datetime import date, datetime, time

from pydantic import NaiveDatetime
from app.utils.clock import utc_now
from sqlmodel import SQLModel, Field
import sqlalchemy as sa
from sqlalchemy import JSON, UniqueConstraint

# Existing event-infra CRUD payloads carry JSON as encoded strings. Both the
# native Python form and the legacy encoded form are valid storage inputs;
# application DTOs still expose lists/dicts through app.utils.json_codec.
metadata = SQLModel.metadata


# ============================================
# 1. РОЛИ
# ============================================

class Role(SQLModel, table=True):
    """Роли пользователей."""
    __tablename__ = "roles"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=50, unique=True)


# ============================================
# 2. ПОЛЬЗОВАТЕЛИ
# ============================================

class User(SQLModel, table=True):
    """Пользователи системы."""
    __tablename__ = "users"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)
    refresh_token: Optional[str] = Field(default=None, max_length=500)

    role_id: int = Field(foreign_key="roles.id")
    username: str = Field(max_length=50, unique=True)
    personal_number: str = Field(max_length=50, unique=True)
    password_hash: str = Field(max_length=255)
    full_name: str = Field(max_length=255)
    email: str = Field(max_length=255, unique=True)

    gender: Optional[str] = Field(default=None, max_length=20)
    additional_info: Optional[str] = None
    # Блокировка владельцем: вход и все сеансы закрыты, пока поле не пусто (наивный UTC).
    blocked_at: Optional[NaiveDatetime] = None
    block_reason: Optional[str] = Field(default=None, max_length=500)
    # Фото профиля — внешняя ссылка http(s) на изображение (файлы на сервер не загружаются).
    avatar_url: Optional[str] = Field(default=None, max_length=500)


# ============================================
# 3. ПРОФИЛИ
# ============================================

class Admin(SQLModel, table=True):
    """Администраторы."""
    __tablename__ = "admins"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", unique=True)
    # Вход администратора — только по уникальному ключу; хранится SHA-256 ключа.
    key_hash: Optional[str] = Field(default=None, max_length=64, unique=True)
    key_created_at: Optional[NaiveDatetime] = None


class Student(SQLModel, table=True):
    """Ученики."""
    __tablename__ = "students"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", unique=True)


class Tutor(SQLModel, table=True):
    """Репетиторы."""
    __tablename__ = "tutors"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", unique=True)


# ============================================
# 4. НАСТРОЙКИ
# ============================================

class StudentSettings(SQLModel, table=True):
    """Настройки ученика."""
    __tablename__ = "student_settings"
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: int = Field(foreign_key="students.id", unique=True)

    status: str = Field(default="ACTIVE", max_length=20)
    timezone_offset: int = Field(default=0)
    schedule_view: str = Field(default="INFORMATIVE", max_length=20)
    display_time_from: str = Field(default="00:00", max_length=5)
    display_time_to: str = Field(default="23:59", max_length=5)
    # Связь с этим учеником создаётся только после его явного согласия.
    require_link_consent: bool = Field(default=True)


class TutorSettings(SQLModel, table=True):
    """Настройки репетитора."""
    __tablename__ = "tutor_settings"
    id: Optional[int] = Field(default=None, primary_key=True)
    tutor_id: int = Field(foreign_key="tutors.id", unique=True)

    hourly_rate: float = Field(default=0.0)
    discount: float = Field(default=0.0)
    timezone_offset: int = Field(default=0)
    work_status: str = Field(default="WORKING", max_length=20)
    schedule_type: str = Field(default="INFORMATIVE", max_length=20)
    display_time_from: str = Field(default="00:00", max_length=5)
    display_time_to: str = Field(default="23:59", max_length=5)
    self_booking_mode: str = Field(default="YES", max_length=20)
    self_booking_whitelist: Optional[List[int] | str] = Field(default=None, sa_type=JSON)
    booking_lead_time_hours: int = Field(default=24)
    cancellation_lead_time_hours: int = Field(default=24)
    default_links: Optional[List[Dict[str, str]] | str] = Field(default=None, sa_type=JSON)
    # Значение по умолчанию для новых связей: запись ученика без подтверждения.
    auto_confirm_bookings: bool = Field(default=True)
    # Связь с этим репетитором создаётся только после его явного согласия.
    require_link_consent: bool = Field(default=True)
    # Отпуск/болезнь с границами (наивный UTC). Пока период идёт, запись закрыта,
    # уроки периода помечаются, начавшиеся закрывает система.
    absence_status: Optional[str] = Field(default=None, max_length=20)
    absence_from: Optional[NaiveDatetime] = None
    absence_to: Optional[NaiveDatetime] = None


# ============================================
# 5. КОНФИГУРАЦИИ (связь ученик-репетитор)
# ============================================

class Configuration(SQLModel, table=True):
    """Конфигурация связи ученик-репетитор."""
    __tablename__ = "configurations"
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: int = Field(foreign_key="students.id")
    tutor_id: int = Field(foreign_key="tutors.id")

    hourly_rate: float = Field(default=0.0)
    discount: float = Field(default=0.0)
    slot_step_minutes: int = Field(default=60)
    allow_self_booking: bool = Field(default=True)
    booking_lead_time_hours: int = Field(default=24)
    cancellation_lead_time_hours: int = Field(default=24)
    notifications_enabled: bool = Field(default=True)
    notification_lead_time_hours: int = Field(default=24)
    default_links: Optional[List[Dict[str, str]] | str] = Field(default=None, sa_type=JSON)
    allow_unpaid_lesson: bool = Field(default=False)
    student_notes: Optional[str] = None
    link_visibility_enabled: bool = Field(default=False)
    link_lead_time_minutes: int = Field(default=0)
    # Запись ученика сразу подтверждена (False — заявка ждёт решения репетитора).
    auto_confirm_bookings: bool = Field(default=True)
    # ACTIVE — связь действует; PENDING — ждёт согласия второй стороны.
    status: str = Field(default="ACTIVE", max_length=20)
    requested_by: Optional[str] = Field(default=None, max_length=20)
    requested_at: Optional[NaiveDatetime] = None

    __table_args__ = (
        UniqueConstraint("student_id", "tutor_id", name="uq_student_tutor"),
    )


# ============================================
# 6. БРОНИ (повторяющиеся блокировки времени)
# ============================================

class Booking(SQLModel, table=True):
    """Бронь — повторяющаяся блокировка времени репетитора."""
    __tablename__ = "bookings"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)
    updated_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)

    tutor_id: int = Field(foreign_key="tutors.id")
    weekday: str = Field(max_length=20)
    start_time: time
    end_time: time

    access_rule: str = Field(default="EVERYONE", max_length=20)
    access_targets: Optional[List[int] | str] = Field(default=None, sa_type=JSON)
    booking_metadata: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)


# ============================================
# 7. УРОКИ
# ============================================

class Lesson(SQLModel, table=True):
    """Уроки."""
    __tablename__ = "lessons"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)
    updated_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)

    tutor_id: int = Field(foreign_key="tutors.id")
    start_time: NaiveDatetime
    end_time: NaiveDatetime
    created_by_id: int

    is_group: bool = Field(default=False)
    status: str = Field(default="SCHEDULED", max_length=20)
    lesson_settings: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)
    lesson_links: Optional[List[Dict[str, str]] | str] = Field(default=None, sa_type=JSON)
    lesson_metadata: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)
    lesson_descriptions: Optional[str] = None
    # История смены статуса: [{status, by: system|tutor|student, actor_user_id, at, reason, meta}].
    # Отмена, отклонение заявки и закрытие системой фиксируются здесь, а не в lesson_metadata
    # (её репетитор может перезаписать правкой урока).
    status_history: Optional[List[Dict[str, Any]] | str] = Field(default=None, sa_type=JSON)


class LessonParticipant(SQLModel, table=True):
    """Участники урока."""
    __tablename__ = "lesson_participants"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)
    updated_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)

    lesson_id: int = Field(foreign_key="lessons.id")
    student_id: int = Field(foreign_key="students.id")

    participant_settings: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)
    participant_metadata: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)

    __table_args__ = (
        UniqueConstraint("lesson_id", "student_id", name="uq_lesson_participant"),
    )


# ============================================
# 8. УВЕДОМЛЕНИЯ
# ============================================

class Notification(SQLModel, table=True):
    """Уведомления пользователей."""
    __tablename__ = "notifications"
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: Optional[NaiveDatetime] = Field(default_factory=utc_now)

    user_id: int = Field(foreign_key="users.id", index=True)
    type: str = Field(max_length=50)
    payload: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)
    read_at: Optional[NaiveDatetime] = Field(default=None)


# ============================================
# 9. ТЕСТИРОВАНИЕ (тесты репетитора, доступ ученикам, попытки)
# ============================================

def _tz(nullable=False):
    return sa.Column(sa.DateTime(timezone=True), nullable=nullable)


class Quiz(SQLModel, table=True):
    """Тест репетитора. Задания — JSON-массив; изменение повышает версию."""
    __tablename__ = "quizzes"
    id: Optional[int] = Field(default=None, primary_key=True)
    owner_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    title: str = Field(max_length=200)
    description: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    tasks: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    version: int = Field(default=1)
    good_percent: int = Field(default=60)
    excellent_percent: int = Field(default=85)
    created_at: datetime = Field(sa_column=_tz())
    updated_at: datetime = Field(sa_column=_tz())


class QuizAccess(SQLModel, table=True):
    """Доступ ученика (users.id) к тесту; репетитор включает и выключает его в любой момент."""
    __tablename__ = "quiz_access"
    __table_args__ = (sa.UniqueConstraint("quiz_id", "student_id", name="uq_quiz_access"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    quiz_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False))
    student_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    granted_at: datetime = Field(sa_column=_tz())


class QuizAttempt(SQLModel, table=True):
    """Попытка прохождения: ответы, результаты автопроверки и оценка репетитора."""
    __tablename__ = "quiz_attempts"
    id: Optional[int] = Field(default=None, primary_key=True)
    quiz_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True))
    student_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    quiz_version: int
    answers: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    results: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    score: float
    max_score: float
    auto_grade: Optional[str] = Field(default=None, max_length=32)
    teacher_grade: Optional[str] = Field(default=None, max_length=32)
    teacher_comment: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    submitted_at: datetime = Field(sa_column=_tz())
    reviewed_at: Optional[datetime] = Field(default=None, sa_column=_tz(nullable=True))


# ============================================
# 10. ДОСКИ (совместное рисование в реальном времени)
# ============================================

class Board(SQLModel, table=True):
    """Доска: свободная (вход по коду, сервер хранит только HMAC кода) или доска урока (lesson_id)."""
    __tablename__ = "boards"
    id: str = Field(sa_column=sa.Column(sa.String(40), primary_key=True))
    owner_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    title: str = Field(sa_column=sa.Column(sa.String(120), nullable=False, server_default=""))
    created_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    code_lookup: Optional[str] = Field(default=None, sa_column=sa.Column(sa.String(64), nullable=True, unique=True))
    creator_key: Optional[str] = Field(default=None, sa_column=sa.Column(sa.String(40), nullable=True))
    last_active_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), index=True))
    saved_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(sa.DateTime(timezone=True), nullable=True))
    # Доска урока: своя у каждого урока, без кода; входят репетитор урока и записанные ученики.
    lesson_id: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True, unique=True))
    # «Редактирую только я»: все, кроме создателя, только смотрят; личные запреты при этом сохраняются.
    edit_lock: bool = Field(default=False, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.false()))
    # Новые участники входят в режиме просмотра (создатель разрешает рисовать по одному).
    new_readonly: bool = Field(default=False, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.false()))


class BoardStroke(SQLModel, table=True):
    """Снимок штрихов доски; перезаписывается автосохранением, порядок — по id."""
    __tablename__ = "board_strokes"
    __table_args__ = (sa.Index("ix_board_strokes_board_id_id", "board_id", "id"),)
    id: Optional[int] = Field(default=None, sa_column=sa.Column(sa.BigInteger, primary_key=True, autoincrement=True))
    board_id: str = Field(sa_column=sa.Column(sa.String(40), sa.ForeignKey("boards.id", ondelete="CASCADE"), nullable=False))
    stroke_key: str = Field(sa_column=sa.Column(sa.String(40), nullable=False))
    author_key: str = Field(sa_column=sa.Column(sa.String(40), nullable=False))
    tool: str = Field(sa_column=sa.Column(sa.String(16), nullable=False))
    color: str = Field(sa_column=sa.Column(sa.String(7), nullable=False))
    width: int = Field(sa_column=sa.Column(sa.SmallInteger, nullable=False))
    points: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    # Картинка (tool = image): ключ файла в board_images; pts — углы [x0, y0, x1, y1].
    image: Optional[str] = Field(default=None, sa_column=sa.Column(sa.String(40), nullable=True))
    # Непрозрачность объекта, % (5–100); надпись (tool = text) вписана в рамку pts.
    opacity: int = Field(default=100, sa_column=sa.Column(sa.SmallInteger, nullable=False, server_default="100"))
    text: Optional[str] = Field(default=None, sa_column=sa.Column(sa.Text, nullable=True))
    created_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))


class BoardImage(SQLModel, table=True):
    """Картинка, вставленная на доску (скриншот, фото). Файл хранится в БД; на доске его
    показывает элемент board_strokes с tool = image. Неиспользуемые файлы удаляет автосохранение."""
    __tablename__ = "board_images"
    board_id: str = Field(sa_column=sa.Column(sa.String(40), sa.ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True))
    image_key: str = Field(sa_column=sa.Column(sa.String(40), primary_key=True))
    author_key: str = Field(sa_column=sa.Column(sa.String(40), nullable=False))
    mime: str = Field(sa_column=sa.Column(sa.String(16), nullable=False))
    width: int = Field(sa_column=sa.Column(sa.Integer, nullable=False))
    height: int = Field(sa_column=sa.Column(sa.Integer, nullable=False))
    size: int = Field(sa_column=sa.Column(sa.Integer, nullable=False))
    data: bytes = Field(sa_column=sa.Column(sa.LargeBinary, nullable=False))
    created_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))


class BoardChatMessage(SQLModel, table=True):
    """Сообщения чата доски (хранятся последние N)."""
    __tablename__ = "board_chat_messages"
    __table_args__ = (sa.Index("ix_board_chat_messages_board_id_id", "board_id", "id"),)
    id: Optional[int] = Field(default=None, sa_column=sa.Column(sa.BigInteger, primary_key=True, autoincrement=True))
    board_id: str = Field(sa_column=sa.Column(sa.String(40), sa.ForeignKey("boards.id", ondelete="CASCADE"), nullable=False))
    author_key: str = Field(sa_column=sa.Column(sa.String(40), nullable=False))
    name: str = Field(sa_column=sa.Column(sa.String(32), nullable=False))
    color: str = Field(sa_column=sa.Column(sa.String(7), nullable=False))
    text: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    created_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))


class BoardMember(SQLModel, table=True):
    """Кто входил на доску (повторный вход без кода); banned — исключён владельцем,
    readonly — создатель доски оставил ему только просмотр."""
    __tablename__ = "board_members"
    board_id: str = Field(sa_column=sa.Column(sa.String(40), sa.ForeignKey("boards.id", ondelete="CASCADE"), primary_key=True))
    author_key: str = Field(sa_column=sa.Column(sa.String(40), primary_key=True))
    banned: bool = Field(default=False, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.false()))
    readonly: bool = Field(default=False, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.false()))
    joined_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    # Пользователь платформы (имя в списке участников у создателя) и последний вход на доску.
    user_id: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True))
    last_seen_at: Optional[datetime] = Field(default=None, sa_column=_tz(nullable=True))


# ============================================
# 11. БЛОГ РЕПЕТИТОРА
# ============================================

class BlogPost(SQLModel, table=True):
    """Запись личного блога репетитора (Markdown). Черновик виден только автору."""
    __tablename__ = "blog_posts"
    __table_args__ = (sa.Index("ix_blog_posts_status_published", "status", "published_at"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    author_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    title: str = Field(max_length=200)
    body: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    tags: str = Field(sa_column=sa.Column(sa.Text, nullable=False, server_default="[]"))
    status: str = Field(default="draft", max_length=16)
    pinned: bool = Field(default=False, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.false()))
    created_at: datetime = Field(sa_column=_tz())
    updated_at: datetime = Field(sa_column=_tz())
    published_at: Optional[datetime] = Field(default=None, sa_column=_tz(nullable=True))


class BlogComment(SQLModel, table=True):
    """Комментарий к опубликованной записи; пишет вошедший пользователь."""
    __tablename__ = "blog_comments"
    __table_args__ = (sa.Index("ix_blog_comments_post_id_id", "post_id", "id"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    post_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("blog_posts.id", ondelete="CASCADE"), nullable=False))
    author_id: int = Field(sa_column=sa.Column(sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False))
    text: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    created_at: datetime = Field(sa_column=_tz())
    # Ответ на комментарий той же записи; удаление родителя удаляет ответы.
    parent_id: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("blog_comments.id", ondelete="CASCADE"), nullable=True))


class BlogPostLike(SQLModel, table=True):
    """Отметка «нравится» записи блога: один пользователь — одна отметка."""
    __tablename__ = "blog_post_likes"
    post_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("blog_posts.id", ondelete="CASCADE"), primary_key=True))
    user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True))
    created_at: datetime = Field(sa_column=_tz())


class ChatMessage(SQLModel, table=True):
    """Личное сообщение: один диалог на пару «репетитор — ученик» (пока есть связь, можно писать)."""
    __tablename__ = "chat_messages"
    __table_args__ = (sa.Index("ix_chat_messages_pair_id", "tutor_user_id", "student_user_id", "id"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    tutor_user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False))
    student_user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False))
    sender_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False))
    text: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    created_at: datetime = Field(sa_column=_tz())
    read_at: Optional[datetime] = Field(default=None, sa_column=_tz(nullable=True))


class RoadmapCard(SQLModel, table=True):
    """Карточка дорожной карты ученика у репетитора: дорожка, место в цепочке, Markdown, урок и тест."""
    __tablename__ = "roadmap_cards"
    __table_args__ = (
        sa.Index("ix_roadmap_cards_pair_position", "tutor_user_id", "student_user_id", "position"),
        sa.Index("ix_roadmap_cards_student_homework", "student_user_id", postgresql_where=sa.text("is_homework")),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    tutor_user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False))
    student_user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False))
    # inbox — не распределено, planned — запланировано, progress — в процессе, done — выполнено.
    lane: str = Field(sa_column=sa.Column(sa.String(16), nullable=False, server_default="inbox"))
    position: int = Field(sa_column=sa.Column(sa.Integer, nullable=False))
    text: str = Field(default="", sa_column=sa.Column(sa.Text, nullable=False, server_default=""))
    lesson_id: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("lessons.id", ondelete="SET NULL"), nullable=True))
    quiz_id: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("quizzes.id", ondelete="SET NULL"), nullable=True))
    created_at: datetime = Field(sa_column=_tz())
    updated_at: datetime = Field(sa_column=_tz())
    # Домашнее задание: срок сдачи (дата) и отметка ученика «выполнил» с коротким комментарием.
    is_homework: bool = Field(default=False, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.false()))
    due_date: Optional[date] = Field(default=None, sa_column=sa.Column(sa.Date, nullable=True))
    done_at: Optional[datetime] = Field(default=None, sa_column=_tz(nullable=True))
    done_note: Optional[str] = Field(default=None, sa_column=sa.Column(sa.Text, nullable=True))


class LessonSummary(SQLModel, table=True):
    """Итог урока (Markdown): один на урок, пишет репетитор, видят участники."""
    __tablename__ = "lesson_summaries"
    lesson_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True))
    text: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    updated_at: datetime = Field(sa_column=_tz())


class RoadmapLessonMark(SQLModel, table=True):
    """Урок уже выдал ученику автоматическую карточку: удалённая карточка не восстанавливается."""
    __tablename__ = "roadmap_lesson_marks"
    lesson_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True))
    student_user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True))
    created_at: datetime = Field(sa_column=_tz())


class SiteBlock(SQLModel, table=True):
    """Блок гостевой страницы: вид, заголовок, текст в Markdown и пункты (для преимуществ, шагов, вопросов)."""
    __tablename__ = "site_blocks"
    id: Optional[int] = Field(default=None, primary_key=True)
    position: int = Field(default=0)
    kind: str = Field(max_length=16)
    title: str = Field(default="", max_length=200)
    body: str = Field(default="", sa_column=sa.Column(sa.Text, nullable=False, server_default=""))
    # JSON-список пунктов [{"title": ..., "body": ...}] — тексты пунктов тоже в Markdown.
    items: str = Field(default="[]", sa_column=sa.Column(sa.Text, nullable=False, server_default="[]"))
    visible: bool = Field(default=True, sa_column=sa.Column(sa.Boolean, nullable=False, server_default=sa.true()))
    updated_at: datetime = Field(sa_column=_tz())


class AdminAudit(SQLModel, table=True):
    """Журнал действий администратора: кто, что, над чем, когда, откуда."""
    __tablename__ = "admin_audit"
    __table_args__ = (sa.Index("ix_admin_audit_created_at", "created_at"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: NaiveDatetime = Field(default_factory=utc_now)
    admin_user_id: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    action: str = Field(max_length=64)
    target: Optional[str] = Field(default=None, max_length=255)
    details: Optional[Dict[str, Any] | str] = Field(default=None, sa_type=JSON)
    ip: Optional[str] = Field(default=None, max_length=64)


# ============================================
# АВТОСБОР СХЕМ
# ============================================

def get_all_schemas():
    """Автоматически собирает все SQLModel-таблицы из текущего модуля."""
    import sys
    module = sys.modules[__name__]
    schemas = {}
    for attr_name in dir(module):
        attr = getattr(module, attr_name)
        if (
            isinstance(attr, type)
            and issubclass(attr, SQLModel)
            and attr != SQLModel
            and hasattr(attr, "__table__")
        ):
            schemas[attr.__tablename__] = attr
    return schemas


class PlatformSetting(SQLModel, table=True):
    """Глобальная настройка платформы, которую владелец меняет в админ-панели (ключ → JSON-значение).
    Нет записи — действует значение по умолчанию из окружения."""
    __tablename__ = "platform_settings"
    key: str = Field(sa_column=sa.Column(sa.String(64), primary_key=True))
    value: str = Field(sa_column=sa.Column(sa.Text, nullable=False))
    updated_at: datetime = Field(sa_column=_tz())
    updated_by: Optional[int] = Field(default=None, sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))


class PasswordReset(SQLModel, table=True):
    """Запрос восстановления пароля: хранится только хеш одноразового токена из письма.
    Ссылка действует час; использованная или устаревшая не принимается. Удаляется вместе с аккаунтом."""
    __tablename__ = "password_resets"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    token_hash: str = Field(sa_column=sa.Column(sa.String(64), nullable=False, unique=True))
    created_at: Optional[datetime] = Field(default=None, sa_column=sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")))
    expires_at: datetime = Field(sa_column=_tz())
    used_at: Optional[datetime] = Field(default=None, sa_column=_tz(nullable=True))
    ip: Optional[str] = Field(default=None, sa_column=sa.Column(sa.String(64), nullable=True))


class PdConsent(SQLModel, table=True):
    """Согласие пользователя на обработку персональных данных (152-ФЗ): редакция политики и момент.
    Удаляется вместе с аккаунтом — удаление аккаунта и есть отзыв согласия."""
    __tablename__ = "pd_consents"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    policy_version: int = Field(sa_column=sa.Column(sa.Integer, nullable=False))
    policy_text: Optional[str] = Field(default=None, sa_column=sa.Column(sa.Text, nullable=True))
    accepted_at: datetime = Field(sa_column=_tz())

    __table_args__ = (
        sa.Index("uq_pd_consents_snapshot", "user_id", "policy_version", unique=True,
                 postgresql_where=sa.text("policy_text IS NOT NULL")),
    )


class OnboardingProgress(SQLModel, table=True):
    """Прогресс пользователя по сценарию онбординга: пройден (done) или скрыт (dismissed).
    Нет записи — сценарий не начат или сброшен кнопкой «Пройти снова»."""
    __tablename__ = "onboarding_progress"
    user_id: int = Field(sa_column=sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True))
    scenario_key: str = Field(sa_column=sa.Column(sa.String(64), primary_key=True))
    state: str = Field(sa_column=sa.Column(sa.String(16), nullable=False))
    updated_at: datetime = Field(sa_column=_tz())
