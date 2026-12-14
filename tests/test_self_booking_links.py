# Ссылки на звонок у урока, на который ученик записался сам: из его конфигурации,
# а если в ней ссылок нет — из общих настроек репетитора (как у уроков репетитора).
# Запуск: pytest tests/test_self_booking_links.py -q
import asyncio
import datetime

from core.utils.security import create_access_token
from app.utils.json_codec import parse_row
from app.scenarios.student.lessons import StudentCreateLessonDTO, StudentCreateLessonScenario
from tests.test_price_snapshot import DummyMetrics, StubDB, WEEKDAYS, dt, iso, seed_pair

TUTOR_LINK = {"alias": "Телемост", "url": "https://telemost.yandex.ru/j/1234567890"}
OWN_LINK = {"alias": "Zoom", "url": "https://zoom.us/j/42"}


def book(config_links, tutor_links):
    db = StubDB()
    seed_pair(db)
    db.configs[0]["default_links"] = config_links
    db.tutor_settings[42]["default_links"] = tutor_links
    day = dt(4, 10)
    db.bookings.append({
        "id": 1, "tutor_id": 42, "weekday": WEEKDAYS[day.weekday()],
        "start_time": datetime.time(8, 0), "end_time": datetime.time(18, 0),
        "access_rule": "EVERYONE", "access_targets": None,
    })
    sc = StudentCreateLessonScenario(db=db, metrics=DummyMetrics())
    dto = StudentCreateLessonDTO(
        access_token=create_access_token(11, "student"), tutor_user_id=7,
        start_time=iso(4, 10), end_time=iso(4, 11),
    )
    res = asyncio.run(sc.execute(dto))
    stored = parse_row("lessons", db.lessons[res.lesson_id]).get("lesson_links")
    return res.lesson_links, stored


def test_links_fall_back_to_tutor_settings():
    returned, stored = book(None, [TUTOR_LINK])
    assert returned == [TUTOR_LINK]
    assert stored == [TUTOR_LINK]


def test_empty_config_links_fall_back_too():
    returned, stored = book([], [TUTOR_LINK])
    assert stored == [TUTOR_LINK]


def test_own_config_links_win():
    returned, stored = book([OWN_LINK], [TUTOR_LINK])
    assert stored == [OWN_LINK]


def test_no_links_anywhere():
    returned, stored = book(None, None)
    assert not stored
