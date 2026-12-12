# Дорожная карта ученика: права репетитора и ученика, автокарточки уроков, порядок цепочки.
# Юнит-часть работает всегда; сквозной сценарий на PostgreSQL — при SHAD_RUN_DB_TESTS=1
# (только отдельная TEST_DB_URL; созданные аккаунты удаляются, карточки — каскадно).
import asyncio
import os
import secrets
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from core import ConflictError, NotFoundError
from pydantic import ValidationError as PydanticError

from app.core.exceptions import ForbiddenError
from app.scenarios.roadmap import cards as roadmap

TUTOR, STUDENT = 5, 6


class Stub:
    """Минимальная БД: статус связи пары и набор карточек."""
    def __init__(self, link='ACTIVE', card_ids=(), fail=False):
        self.link, self.card_ids, self.fail = link, list(card_ids), fail
        self.writes = []

    async def query(self, sql, params, **kw):
        if self.fail:
            raise RuntimeError('db down')
        if sql.startswith('SELECT c.status FROM configurations'):
            return [{'status': self.link}] if self.link else []
        if sql.startswith('SELECT 1 AS x FROM roadmap_cards'):
            return [{'x': 1}] if self.card_ids else []
        if sql.startswith('SELECT id FROM roadmap_cards'):
            return [{'id': i} for i in self.card_ids]
        if sql.startswith('SELECT * FROM roadmap_cards WHERE id'):
            return [{'id': params['id'], 'student_user_id': STUDENT}] if params['id'] in self.card_ids else []
        self.writes.append(sql)
        return []


def run(coro):
    return asyncio.run(coro)


def test_lane_and_text_are_validated():
    with pytest.raises(PydanticError):
        roadmap.CardCreateDTO(me_id=TUTOR, student_user_id=STUDENT, lane='archive')
    with pytest.raises(PydanticError):
        roadmap.CardUpdateDTO(me_id=TUTOR, card_id=1, text='x' * (roadmap.TEXT_MAX + 1))
    dto = roadmap.CardCreateDTO(me_id=TUTOR, student_user_id=STUDENT, text='  ## Тема\r\n  ')
    assert dto.lane == 'inbox' and dto.text == '## Тема'
    assert roadmap.LANES == ('inbox', 'planned', 'progress', 'done')


def test_tutor_edits_only_with_active_link():
    run(roadmap._writable(Stub('ACTIVE'), TUTOR, STUDENT))
    with pytest.raises(ForbiddenError):  # связь ждёт согласия
        run(roadmap._writable(Stub('PENDING'), TUTOR, STUDENT))
    with pytest.raises(ForbiddenError):  # связь удалена, карточки остались — только чтение
        run(roadmap._writable(Stub(None, card_ids=[1]), TUTOR, STUDENT))
    with pytest.raises(NotFoundError):  # чужой ученик
        run(roadmap._writable(Stub(None), TUTOR, STUDENT))


def test_map_is_readable_with_link_or_remaining_cards():
    assert run(roadmap._readable(Stub('ACTIVE'), TUTOR, STUDENT)) is True
    assert run(roadmap._readable(Stub('PENDING'), TUTOR, STUDENT)) is False
    assert run(roadmap._readable(Stub(None, card_ids=[3]), TUTOR, STUDENT)) is False
    with pytest.raises(NotFoundError):
        run(roadmap._readable(Stub(None), TUTOR, STUDENT))


def test_reorder_requires_the_whole_current_chain():
    db = Stub(card_ids=[1, 2, 3])
    with pytest.raises(ConflictError):
        run(roadmap.Reorder(db=db).execute(roadmap.ReorderDTO(me_id=TUTOR, student_user_id=STUDENT, card_ids=[3, 1])))
    with pytest.raises(Exception):
        run(roadmap.Reorder(db=db).execute(roadmap.ReorderDTO(me_id=TUTOR, student_user_id=STUDENT,
                                                              card_ids=[3, 3, 1])))
    done = run(roadmap.Reorder(db=db).execute(roadmap.ReorderDTO(me_id=TUTOR, student_user_id=STUDENT,
                                                                 card_ids=[3, 1, 2])))
    assert done.card_ids == [3, 1, 2] and any('unnest' in sql for sql in db.writes)


def test_card_issue_never_breaks_lesson_flow():
    assert run(roadmap.issue_lesson_cards(Stub(fail=True), 1)) == 0


def test_lesson_cards_skip_requests_and_are_issued_once():
    sql = roadmap.ISSUE_SQL
    assert "NOT IN ('PENDING', 'REJECTED')" in sql
    assert 'ON CONFLICT DO NOTHING' in sql and 'roadmap_lesson_marks' in sql


# ---------- сквозной сценарий на PostgreSQL ----------

@pytest.mark.integration
@pytest.mark.skipif(os.getenv("SHAD_RUN_DB_TESTS") != "1", reason="Set SHAD_RUN_DB_TESTS=1")
def test_roadmap_on_postgresql(monkeypatch, tmp_path, configure_test_operator):
    from scripts.db_config import select_database
    from scripts.migrate import migrate
    for name in ("DB_URL", "DB_URL_ASYNC"):
        monkeypatch.delenv(name, raising=False)
    url = select_database(test=True)
    migrate()
    configure_test_operator(url)
    from fastapi.testclient import TestClient
    from core.scenario_registry import ScenarioRegistry
    from app.main import app
    registered = dict(ScenarioRegistry._scenarios)
    monkeypatch.setattr(ScenarioRegistry, "_scenarios", registered)
    from app.utils import frontend_log

    monkeypatch.setattr(frontend_log, "LOG_FILE", tmp_path / "frontend.log")
    suffix, password, created = secrets.token_hex(5), secrets.token_hex(12), []

    with TestClient(app, raise_server_exceptions=False) as client:
        def request(method, path, actor=None, body=None, status=200):
            headers = {"Authorization": "Bearer " + actor["access_token"]} if actor else {}
            response = client.request(method, "/api/v1" + path, headers=headers, json=body)
            assert response.status_code == status, (method, path, response.status_code, response.text)
            return response.json() if response.content else None

        def register(role, name):
            account = request("POST", "/users/register", body={"pd_consent": True, 
                "role": role, "username": f"map_{suffix}_{name}", "password": password,
                "full_name": f"Карта {name}", "email": f"{suffix}_{name}@example.test"})
            created.append(account)
            return account

        try:
            tutor, other_tutor = register("tutor", "tutor"), register("tutor", "other")
            student, stranger = register("student", "student"), register("student", "stranger")
            tid, sid = tutor["user_id"], student["user_id"]
            for pupil in (student, stranger):
                link = request("POST", "/tutor/configurations", tutor, {"student_user_id": pupil["user_id"]})
                # Если связь требует согласия — ученик подтверждает (уже действующую принять нельзя).
                client.post(f"/api/v1/student/configurations/{link['config_id']}/accept",
                            headers={"Authorization": "Bearer " + pupil["access_token"]})
            assert request("GET", f"/roadmap/students/{sid}", tutor)["cards"] == []

            # Урок создан и ученик добавлен — карточка появляется на «Входящих».
            start = (datetime.now() + timedelta(days=5)).replace(hour=10, minute=0, second=0, microsecond=0)
            lesson = request("POST", "/tutor/lessons", tutor, {
                "start_time": start.isoformat(), "end_time": (start + timedelta(hours=1)).isoformat(),
                "is_group": True})
            lid = lesson["lesson_id"]
            request("POST", f"/tutor/lessons/{lid}/participants", tutor, {"student_user_id": sid})
            request("POST", f"/tutor/lessons/{lid}/participants", tutor, {"student_user_id": stranger["user_id"]})
            cards = request("GET", f"/roadmap/students/{sid}", tutor)["cards"]
            assert len(cards) == 1 and cards[0]["lane"] == "inbox" and cards[0]["text"] == ""
            assert cards[0]["lesson"]["id"] == lid and cards[0]["lesson"]["status"] == "SCHEDULED"
            auto_id = cards[0]["id"]
            # Групповой урок: у каждого участника своя карта и своя карточка.
            assert len(request("GET", f"/roadmap/students/{stranger['user_id']}", tutor)["cards"]) == 1

            # Ученик видит карту, но ничего не меняет; чужие не видят.
            assert [p["tutor"]["user_id"] for p in request("GET", "/roadmap/tutors", student)["items"]] == [tid]
            view = request("GET", f"/roadmap/tutors/{tid}", student)
            assert view["can_edit"] is False and [c["id"] for c in view["cards"]] == [auto_id]
            request("PATCH", f"/roadmap/cards/{auto_id}", student, {"lane": "done"}, status=403)
            request("GET", f"/roadmap/students/{sid}", student, status=403)
            request("GET", f"/roadmap/tutors/{other_tutor['user_id']}", student, status=404)
            request("GET", f"/roadmap/students/{sid}", other_tutor, status=404)
            request("PATCH", f"/roadmap/cards/{auto_id}", other_tutor, {"lane": "done"}, status=404)
            request("DELETE", f"/roadmap/cards/{auto_id}", other_tutor, status=404)

            # Карточка с тестом и текстом; чужой тест и чужой урок не прикрепляются.
            quiz = request("POST", "/testing/tutor/tests", tutor, {
                "title": "Дроби", "description": "Проверка", "tasks": [{
                    "kind": "choice", "variant": "single", "prompt": "1/2 + 1/2 = ?", "points": 1,
                    "data": {"options": ["1", "2"]}, "answer": {"correct": [0]}}]}, status=201)
            foreign = request("POST", "/testing/tutor/tests", other_tutor, {
                "title": "Чужой", "description": "x", "tasks": [{
                    "kind": "choice", "variant": "single", "prompt": "?", "points": 1,
                    "data": {"options": ["a", "b"]}, "answer": {"correct": [0]}}]}, status=201)
            options = request("GET", f"/roadmap/students/{sid}/options", tutor)
            assert [l["id"] for l in options["lessons"]] == [lid] and quiz["id"] in [q["id"] for q in options["quizzes"]]
            bad = client.post(f"/api/v1/roadmap/students/{sid}/cards", json={"quiz_id": foreign["id"]},
                              headers={"Authorization": "Bearer " + tutor["access_token"]})
            assert bad.status_code in (400, 422)
            card = request("POST", f"/roadmap/students/{sid}/cards", tutor, {
                "lane": "planned", "text": "## Дроби\n- сложение", "quiz_id": quiz["id"]}, status=201)
            assert card["quiz"]["title"] == "Дроби" and card["quiz"]["available"] is False
            assert card["quiz"]["last_result"] is None and card["position"] == 2

            # Ученик проходит тест — на карточке виден результат.
            request("PUT", f"/testing/tutor/tests/{quiz['id']}/access/{sid}", tutor, {"enabled": True})
            opened = request("GET", f"/testing/student/tests/{quiz['id']}", student)
            task = opened["tasks"][0]
            request("POST", f"/testing/student/tests/{quiz['id']}/attempts", student, {
                "version": opened["version"],
                "answers": {task["id"]: {"selected": [task["data"]["options"].index("1")]}}}, status=201)
            seen = {c["id"]: c for c in request("GET", f"/roadmap/tutors/{tid}", student)["cards"]}
            assert seen[card["id"]]["quiz"]["available"] is True
            assert seen[card["id"]]["quiz"]["last_result"]["score"] == 1

            # Правка: дорожка, текст, открепление урока; порядок цепочки.
            edited = request("PATCH", f"/roadmap/cards/{auto_id}", tutor, {"lane": "done", "text": "Итог"})
            assert edited["lane"] == "done" and edited["text"] == "Итог" and edited["lesson"]["id"] == lid
            assert request("PATCH", f"/roadmap/cards/{auto_id}", tutor, {"lesson_id": 0})["lesson"] is None
            assert request("PATCH", f"/roadmap/cards/{auto_id}", tutor, {"lesson_id": lid})["lesson"]["id"] == lid
            request("PUT", f"/roadmap/students/{sid}/order", tutor, {"card_ids": [card["id"]]}, status=409)
            request("PUT", f"/roadmap/students/{sid}/order", tutor, {"card_ids": [card["id"], auto_id]})
            assert [c["id"] for c in request("GET", f"/roadmap/students/{sid}", tutor)["cards"]] == [card["id"], auto_id]

            # Удалённая карточка урока не восстанавливается при повторном добавлении ученика.
            request("DELETE", f"/roadmap/cards/{auto_id}", tutor)
            request("DELETE", f"/tutor/lessons/{lid}/participants/{sid}", tutor)
            request("POST", f"/tutor/lessons/{lid}/participants", tutor, {"student_user_id": sid})
            assert [c["id"] for c in request("GET", f"/roadmap/students/{sid}", tutor)["cards"]] == [card["id"]]
            # Но урок можно прикрепить к новой карточке вручную.
            manual = request("POST", f"/roadmap/students/{sid}/cards", tutor, {"lesson_id": lid}, status=201)
            assert manual["lesson"]["id"] == lid and manual["lane"] == "inbox"

            # Итог урока: пишет репетитор урока, видят участники и карточка с этим уроком.
            assert request("GET", f"/tutor/lessons/{lid}", tutor)["summary"] is None
            request("PUT", f"/roadmap/lessons/{lid}/summary", other_tutor, {"text": "чужой"}, status=404)
            request("PUT", f"/roadmap/lessons/{lid}/summary", student, {"text": "ученик"}, status=403)
            saved = request("PUT", f"/roadmap/lessons/{lid}/summary", tutor, {"text": "  **Прошли** дроби\r\n"})
            assert saved["text"] == "**Прошли** дроби" and saved["updated_at"]
            assert request("GET", f"/student/lessons/{lid}", student)["summary"] == "**Прошли** дроби"
            assert request("GET", f"/student/lessons/{lid}", stranger)["summary"] == "**Прошли** дроби"
            assert request("GET", f"/roadmap/tutors/{tid}", student)["cards"][-1]["lesson"]["summary"] == "**Прошли** дроби"
            assert request("PUT", f"/roadmap/lessons/{lid}/summary", tutor, {"text": " "})["text"] is None
            assert request("GET", f"/tutor/lessons/{lid}", tutor)["summary"] is None

            # Домашнее задание: пометка и срок у репетитора, отметка «выполнил» у ученика.
            assert card["homework"] is None and request("GET", "/roadmap/homework", student)["items"] == []
            hw = request("PATCH", f"/roadmap/cards/{manual['id']}", tutor, {"is_homework": True, "due_date": "2030-01-15"})
            assert hw["homework"] == {"due_date": "2030-01-15", "done_at": None, "note": None}
            nodue = request("POST", f"/roadmap/students/{sid}/cards", tutor,
                            {"text": "Без срока", "is_homework": True}, status=201)
            assert nodue["homework"]["due_date"] is None
            listed = request("GET", "/roadmap/homework", student)["items"]
            assert [i["card"]["id"] for i in listed] == [manual["id"], nodue["id"]]
            assert listed[0]["tutor"]["user_id"] == tid and listed[0]["linked"] is True
            # Ученик узнаёт о каждом новом задании (пометка карточки и новая карточка-задание).
            assigned = [n for n in request("GET", "/notifications", student)["notifications"]
                        if n.get("type") == "homework_assigned"]
            assert len(assigned) == 2
            assert any("к 15.01.2030" in n["text"] for n in assigned)
            bad = client.put(f"/api/v1/roadmap/cards/{card['id']}/done", json={},
                             headers={"Authorization": "Bearer " + student["access_token"]})
            assert bad.status_code in (400, 422)  # не задание
            request("PUT", f"/roadmap/cards/{manual['id']}/done", stranger, {}, status=404)
            request("PUT", f"/roadmap/cards/{manual['id']}/done", tutor, {}, status=403)
            done = request("PUT", f"/roadmap/cards/{manual['id']}/done", student, {"note": "  решил все  "})
            assert done["homework"]["done_at"] and done["homework"]["note"] == "решил все"
            assert done["lane"] == "inbox"  # дорожки двигает только репетитор
            notes = request("GET", "/notifications", tutor)["notifications"]
            assert sum(n.get("type") == "homework_done" for n in notes) == 1
            listed = request("GET", "/roadmap/homework", student)["items"]
            assert [i["card"]["id"] for i in listed] == [nodue["id"], manual["id"]]  # выполненные — в конце
            undone = request("DELETE", f"/roadmap/cards/{manual['id']}/done", student)
            assert undone["homework"]["done_at"] is None and undone["homework"]["note"] is None
            request("PUT", f"/roadmap/cards/{manual['id']}/done", student, {})
            notes = request("GET", "/notifications", tutor)["notifications"]
            assert sum(n.get("type") == "homework_done" for n in notes) == 2  # новая сдача после снятия отметки
            # Репетитор возвращает на доработку, убирает срок, затем снимает пометку ДЗ.
            back = request("PATCH", f"/roadmap/cards/{manual['id']}", tutor, {"reset_done": True, "due_date": ""})
            assert back["homework"] == {"due_date": None, "done_at": None, "note": None}
            returned = [n for n in request("GET", "/notifications", student)["notifications"]
                        if n.get("type") == "homework_returned"]
            assert len(returned) == 1
            # Повторный возврат невыполненного задания не шлёт уведомление.
            request("PATCH", f"/roadmap/cards/{manual['id']}", tutor, {"reset_done": True})
            assert sum(n.get("type") == "homework_returned"
                       for n in request("GET", "/notifications", student)["notifications"]) == 1
            request("PATCH", f"/roadmap/cards/{manual['id']}", tutor, {"due_date": "2030-02-30"}, status=422)
            plain = request("PATCH", f"/roadmap/cards/{manual['id']}", tutor, {"is_homework": False})
            assert plain["homework"] is None
            assert [i["card"]["id"] for i in request("GET", "/roadmap/homework", student)["items"]] == [nodue["id"]]
        finally:
            for account in reversed(created):
                client.post("/api/v1/users/me/delete", headers={"Authorization": "Bearer " + account["access_token"]},
                            json={})
