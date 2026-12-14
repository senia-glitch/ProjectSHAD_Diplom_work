"""Персональные данные пользователя (152-ФЗ): согласие и выгрузка своих данных.

Согласие даётся при регистрации и подтверждается заново, когда владелец выпускает новую
редакцию политики. Отзыв согласия — удаление аккаунта (delete_me): журнал согласий
удаляется вместе с пользователем. Выгрузка отдаёт данные, относящиеся к самому
пользователю: учётную запись, учебную работу, свои сообщения и материалы (ст. 14 152-ФЗ).
"""
from datetime import datetime, timezone
from typing import Any

from core import BaseScenario, ConflictError, NotFoundError, register_scenario
from pydantic import BaseModel, Field

from app.scenarios.boards.boards import user_key
from app.scenarios.site.privacy import PrivacyPolicy, current_policy, published_policy

CONSENT_ROLES = ('student', 'tutor')  # администратор — сам оператор, согласие не даёт
SECRET_COLUMNS = {'password_hash', 'refresh_token', 'key_hash', 'code_lookup', 'creator_key', 'author_key'}


class MeDTO(BaseModel):
    me_id: int = Field(gt=0)
    role: str


class ConsentAcceptDTO(MeDTO):
    version: int = Field(gt=0)


class ConsentStatus(BaseModel):
    required: bool
    current_version: int
    accepted_version: int | None = None
    accepted_at: datetime | None = None


class PersonalDataExport(BaseModel):
    generated_at: datetime
    policy_version: int
    account: dict[str, Any]
    sections: dict[str, list[dict[str, Any]]]


async def record_consent(db, user_id: int, policy: PrivacyPolicy) -> None:
    await db.query(
        'INSERT INTO pd_consents (user_id, policy_version, policy_text, accepted_at) VALUES (:u, :v, :text, :now) '
        'ON CONFLICT (user_id, policy_version) WHERE policy_text IS NOT NULL DO NOTHING RETURNING id',
        {'u': user_id, 'v': policy.version, 'text': policy.text, 'now': datetime.now(timezone.utc)}, channel='write')


async def consent_status(db, user_id: int, role: str) -> ConsentStatus:
    policy = await current_policy(db)
    rows = await db.query(
        'SELECT policy_version, accepted_at FROM pd_consents WHERE user_id = :u '
        'ORDER BY policy_version DESC, accepted_at DESC LIMIT 1', {'u': user_id})
    last = rows[0] if rows else None
    accepted = last['policy_version'] if last else None
    required = role in CONSENT_ROLES and (accepted is None or accepted < policy.version)
    return ConsentStatus(required=required, current_version=policy.version, accepted_version=accepted,
                         accepted_at=last['accepted_at'] if last else None)


@register_scenario('users.consent_status', dto=MeDTO, response=ConsentStatus)
class ConsentStatusScenario(BaseScenario):
    """Нужно ли подтвердить согласие с действующей редакцией политики."""
    async def execute(self, dto):
        return await consent_status(self._db, dto.me_id, dto.role)


@register_scenario('users.consent_accept', dto=ConsentAcceptDTO, response=ConsentStatus)
class ConsentAcceptScenario(BaseScenario):
    """Согласие с действующей редакцией; версия из запроса защищает от согласия с непрочитанным текстом."""
    async def execute(self, dto):
        policy = await published_policy(self._db)
        if dto.version != policy.version:
            raise ConflictError('Вышла новая редакция политики — обновите страницу и ознакомьтесь с ней')
        status = await consent_status(self._db, dto.me_id, dto.role)
        if status.accepted_version is None or status.accepted_version < policy.version:
            await record_consent(self._db, dto.me_id, policy)
        return await consent_status(self._db, dto.me_id, dto.role)


def _row(row: dict) -> dict:
    return {k: v for k, v in row.items() if k not in SECRET_COLUMNS}


@register_scenario('users.export_me', dto=MeDTO, response=PersonalDataExport)
class ExportMyDataScenario(BaseScenario):
    """Все данные пользователя одним JSON-документом."""
    async def execute(self, dto):
        db, uid = self._db, dto.me_id
        accounts = await db.query(
            'SELECT u.id, u.username, u.full_name, u.email, u.personal_number, u.gender, u.additional_info, '
            'u.avatar_url, u.created_at, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id '
            'WHERE u.id = :u', {'u': uid})
        if not accounts:
            raise NotFoundError('Пользователь не найден')
        account = _row(accounts[0])
        sections: dict[str, list[dict]] = {}

        async def put(name, sql, params=None):
            sections[name] = [_row(r) for r in await db.query(sql, params or {'u': uid})]

        lesson_ids: list[int] = []
        student = await db.query('SELECT id FROM students WHERE user_id = :u', {'u': uid})
        tutor = await db.query('SELECT id FROM tutors WHERE user_id = :u', {'u': uid})
        if student:
            pid = {'p': student[0]['id']}
            await put('settings', 'SELECT * FROM student_settings WHERE student_id = :p', pid)
            await put('tutor_links', 'SELECT c.id, c.student_id, c.tutor_id, c.hourly_rate, c.discount, '
                      'c.slot_step_minutes, c.allow_self_booking, c.booking_lead_time_hours, '
                      'c.cancellation_lead_time_hours, c.notifications_enabled, c.notification_lead_time_hours, '
                      'c.default_links, c.allow_unpaid_lesson, c.link_visibility_enabled, c.link_lead_time_minutes, '
                      'c.auto_confirm_bookings, c.status, c.requested_by, c.requested_at, '
                      'u.full_name AS tutor_name FROM configurations c '
                      'JOIN tutors t ON t.id = c.tutor_id JOIN users u ON u.id = t.user_id '
                      'WHERE c.student_id = :p ORDER BY c.id', pid)
            await put('lessons', 'SELECT l.*, p.participant_settings FROM lessons l '
                      'JOIN lesson_participants p ON p.lesson_id = l.id WHERE p.student_id = :p '
                      'ORDER BY l.start_time, l.id', pid)
            await put('quiz_attempts', 'SELECT * FROM quiz_attempts WHERE student_id = :u ORDER BY id')
        if tutor:
            pid = {'p': tutor[0]['id']}
            await put('settings', 'SELECT * FROM tutor_settings WHERE tutor_id = :p', pid)
            await put('student_links', 'SELECT c.*, u.full_name AS student_name FROM configurations c '
                      'JOIN students s ON s.id = c.student_id JOIN users u ON u.id = s.user_id '
                      'WHERE c.tutor_id = :p ORDER BY c.id', pid)
            await put('lessons', 'SELECT * FROM lessons WHERE tutor_id = :p ORDER BY start_time, id', pid)
            await put('booking_windows', 'SELECT * FROM bookings WHERE tutor_id = :p ORDER BY id', pid)
            await put('quizzes', 'SELECT * FROM quizzes WHERE owner_id = :u ORDER BY id')
        lesson_ids = [r['id'] for r in sections.get('lessons', [])]
        if lesson_ids:
            await put('lesson_summaries', 'SELECT * FROM lesson_summaries WHERE lesson_id = ANY(:ids) '
                      'ORDER BY lesson_id', {'ids': lesson_ids})
        await put('roadmap_cards', 'SELECT * FROM roadmap_cards WHERE student_user_id = :u OR tutor_user_id = :u '
                  'ORDER BY id')
        await put('chat_messages_sent', 'SELECT * FROM chat_messages WHERE sender_id = :u ORDER BY id')
        await put('boards_owned', 'SELECT * FROM boards WHERE owner_id = :u ORDER BY created_at')
        await put('board_chat_messages_sent', 'SELECT * FROM board_chat_messages WHERE author_key = :k ORDER BY id',
                  {'k': user_key(uid)})
        await put('board_memberships', 'SELECT board_id, banned, readonly, joined_at, last_seen_at '
                  'FROM board_members WHERE author_key = :k ORDER BY joined_at', {'k': user_key(uid)})
        # Картинки, вставленные на доски: сведения о файлах (сами файлы открываются на доске).
        await put('board_images_uploaded', 'SELECT board_id, image_key, mime, width, height, size, created_at '
                  'FROM board_images WHERE author_key = :k ORDER BY created_at', {'k': user_key(uid)})
        await put('blog_posts', 'SELECT * FROM blog_posts WHERE author_id = :u ORDER BY id')
        await put('blog_comments', 'SELECT * FROM blog_comments WHERE author_id = :u ORDER BY id')
        await put('blog_likes', 'SELECT * FROM blog_post_likes WHERE user_id = :u ORDER BY created_at')
        await put('notifications', 'SELECT id, type, payload, created_at, read_at FROM notifications '
                  'WHERE user_id = :u ORDER BY id')
        # Восстановление пароля: когда запрашивали и с какого адреса (сами ссылки не хранятся).
        await put('password_resets', 'SELECT created_at, expires_at, used_at, ip FROM password_resets '
                  'WHERE user_id = :u ORDER BY created_at')
        await put('pd_consents', 'SELECT policy_version, policy_text, accepted_at FROM pd_consents WHERE user_id = :u '
                  'ORDER BY accepted_at')
        await put('onboarding_progress', 'SELECT scenario_key, state, updated_at FROM onboarding_progress '
                  'WHERE user_id = :u ORDER BY scenario_key')
        policy = await current_policy(db)
        return PersonalDataExport(generated_at=datetime.now(timezone.utc), policy_version=policy.version,
                                  account=account, sections=sections)
