"""Итог урока: один Markdown-текст на урок.

Пишет и правит репетитор урока на его странице; видят все участники урока
(в ответах tutor_get_lesson / student_get_lesson) и карточки дорожной карты,
к которым урок прикреплён. Пустой текст удаляет итог.
"""
from datetime import datetime, timezone

from core import BaseScenario, NotFoundError, register_scenario
from pydantic import BaseModel, Field, field_validator

SUMMARY_MAX = 20000


class SummaryDTO(BaseModel):
    me_id: int = Field(gt=0)
    lesson_id: int = Field(gt=0)
    text: str = Field(default='', max_length=SUMMARY_MAX)

    @field_validator('text')
    @classmethod
    def clean_text(cls, value):
        return value.replace('\r\n', '\n').strip()


class LessonSummary(BaseModel):
    lesson_id: int
    text: str | None = None
    updated_at: datetime | None = None


async def lesson_summary(db, lesson_id: int) -> LessonSummary:
    """Итог урока для ответов об уроке (права проверяет вызывающий сценарий)."""
    rows = await db.query('SELECT text, updated_at FROM lesson_summaries WHERE lesson_id = :id', {'id': lesson_id})
    if not rows:
        return LessonSummary(lesson_id=lesson_id)
    return LessonSummary(lesson_id=lesson_id, text=rows[0]['text'], updated_at=rows[0]['updated_at'])


@register_scenario('lessons.set_summary', dto=SummaryDTO, response=LessonSummary)
class SetSummary(BaseScenario):
    """Сохранить итог своего урока; пустой текст — удалить итог."""
    async def execute(self, dto):
        own = await self._db.query(
            'SELECT l.id FROM lessons l JOIN tutors t ON t.id = l.tutor_id WHERE l.id = :id AND t.user_id = :me',
            {'id': dto.lesson_id, 'me': dto.me_id})
        if not own:
            raise NotFoundError('Урок не найден')
        if not dto.text:
            await self._db.query('DELETE FROM lesson_summaries WHERE lesson_id = :id RETURNING lesson_id',
                                 {'id': dto.lesson_id}, channel='write')
            return LessonSummary(lesson_id=dto.lesson_id)
        now = datetime.now(timezone.utc)
        rows = await self._db.query(
            'INSERT INTO lesson_summaries (lesson_id, text, updated_at) VALUES (:id, :text, :now) '
            'ON CONFLICT (lesson_id) DO UPDATE SET text = EXCLUDED.text, updated_at = EXCLUDED.updated_at '
            'RETURNING text, updated_at', {'id': dto.lesson_id, 'text': dto.text, 'now': now}, channel='write')
        return LessonSummary(lesson_id=dto.lesson_id, text=rows[0]['text'], updated_at=rows[0]['updated_at'])
