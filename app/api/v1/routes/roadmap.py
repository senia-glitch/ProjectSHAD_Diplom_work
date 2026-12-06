"""Дорожная карта ученика: репетитор ведёт карту и итоги уроков, ученик смотрит карту и отмечает ДЗ."""
from core import run
from datetime import date

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field, field_validator

from app.api.access import external_scenario
from app.api.v1.dependencies import get_current_user
from app.scenarios.roadmap.cards import (DUE_PATTERN, MAX_CARDS, NOTE_MAX, TEXT_MAX, Card, CardCreateDTO, CardDTO,
                                         CardUpdateDTO, Deleted, DoneDTO, HomeworkList, MeDTO, Reordered, ReorderDTO,
                                         Roadmap, RoadmapOptions, RoadmapPartnerList, StudentPairDTO, TutorPairDTO)
from app.scenarios.roadmap.summary import SUMMARY_MAX, LessonSummary, SummaryDTO

router = APIRouter(prefix='/roadmap', tags=['roadmap'])

LANE = '^(inbox|planned|progress|done)$'


class CardCreateBody(BaseModel):
    lane: str = Field(default='inbox', pattern=LANE)
    text: str = Field(default='', max_length=TEXT_MAX)
    lesson_id: int | None = Field(default=None, gt=0)
    quiz_id: int | None = Field(default=None, gt=0)
    is_homework: bool = False
    due_date: date | None = None


class CardUpdateBody(BaseModel):
    """Не переданные поля не меняются; lesson_id/quiz_id = 0 — открепить; due_date = '' — убрать срок."""
    lane: str | None = Field(default=None, pattern=LANE)
    text: str | None = Field(default=None, max_length=TEXT_MAX)
    lesson_id: int | None = Field(default=None, ge=0)
    quiz_id: int | None = Field(default=None, ge=0)
    is_homework: bool | None = None
    due_date: str | None = Field(default=None, pattern=DUE_PATTERN)
    reset_done: bool = False

    @field_validator('due_date')
    @classmethod
    def valid_due(cls, value):
        if value:
            date.fromisoformat(value)  # 2030-02-30 и подобные — 422
        return value


class DoneBody(BaseModel):
    note: str = Field(default='', max_length=NOTE_MAX)


class SummaryBody(BaseModel):
    text: str = Field(default='', max_length=SUMMARY_MAX)


class ReorderBody(BaseModel):
    card_ids: list[int] = Field(max_length=MAX_CARDS)


# ---------- репетитор ----------

@router.get('/students/{student_user_id}', response_model=Roadmap)
@external_scenario('roadmap.tutor_view', core='roadmap.tutor_view')
async def tutor_view(student_user_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.tutor_view', TutorPairDTO(me_id=user['user_id'], student_user_id=student_user_id))


@router.get('/students/{student_user_id}/options', response_model=RoadmapOptions)
@external_scenario('roadmap.options', core='roadmap.options')
async def options(student_user_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.options', TutorPairDTO(me_id=user['user_id'], student_user_id=student_user_id))


@router.post('/students/{student_user_id}/cards', response_model=Card, status_code=201)
@external_scenario('roadmap.create_card', core='roadmap.create_card')
async def create_card(body: CardCreateBody, student_user_id: int = Path(gt=0),
                      user: dict = Depends(get_current_user)):
    return await run('roadmap.create_card', CardCreateDTO(
        me_id=user['user_id'], student_user_id=student_user_id, **body.model_dump()))


@router.put('/students/{student_user_id}/order', response_model=Reordered)
@external_scenario('roadmap.reorder', core='roadmap.reorder')
async def reorder(body: ReorderBody, student_user_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.reorder', ReorderDTO(
        me_id=user['user_id'], student_user_id=student_user_id, card_ids=body.card_ids))


@router.patch('/cards/{card_id}', response_model=Card)
@external_scenario('roadmap.update_card', core='roadmap.update_card')
async def update_card(body: CardUpdateBody, card_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.update_card', CardUpdateDTO(me_id=user['user_id'], card_id=card_id, **body.model_dump()))


@router.delete('/cards/{card_id}', response_model=Deleted)
@external_scenario('roadmap.delete_card', core='roadmap.delete_card')
async def delete_card(card_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.delete_card', CardDTO(me_id=user['user_id'], card_id=card_id))


@router.put('/lessons/{lesson_id}/summary', response_model=LessonSummary)
@external_scenario('lessons.set_summary', core='lessons.set_summary')
async def set_summary(body: SummaryBody, lesson_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('lessons.set_summary', SummaryDTO(me_id=user['user_id'], lesson_id=lesson_id, text=body.text))


# ---------- ученик ----------

@router.get('/tutors', response_model=RoadmapPartnerList)
@external_scenario('roadmap.student_maps', core='roadmap.student_maps')
async def student_maps(user: dict = Depends(get_current_user)):
    return await run('roadmap.student_maps', MeDTO(me_id=user['user_id']))


@router.get('/tutors/{tutor_user_id}', response_model=Roadmap)
@external_scenario('roadmap.student_view', core='roadmap.student_view')
async def student_view(tutor_user_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.student_view', StudentPairDTO(me_id=user['user_id'], tutor_user_id=tutor_user_id))


@router.get('/homework', response_model=HomeworkList)
@external_scenario('roadmap.student_homework', core='roadmap.student_homework')
async def student_homework(user: dict = Depends(get_current_user)):
    return await run('roadmap.student_homework', MeDTO(me_id=user['user_id']))


@router.put('/cards/{card_id}/done', response_model=Card)
@external_scenario('roadmap.homework_done', core='roadmap.homework_done')
async def homework_done(body: DoneBody, card_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.homework_done', DoneDTO(me_id=user['user_id'], card_id=card_id, note=body.note))


@router.delete('/cards/{card_id}/done', response_model=Card)
@external_scenario('roadmap.homework_undo', core='roadmap.homework_undo')
async def homework_undo(card_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    return await run('roadmap.homework_undo', CardDTO(me_id=user['user_id'], card_id=card_id))
