# Уведомления ученику из модуля тестов: открыт доступ к тесту, репетитор проверил результат.
# Запуск: pytest tests/test_testing_notifications.py -q
import asyncio
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.scenarios.testing.access import SetAccess, SetAccessDTO
from app.scenarios.testing.attempts import ReviewAttempt, ReviewDTO

TUTOR, STUDENT = 10, 20


class Stub:
    def __init__(self, granted=False, grade=None, comment=''):
        self.granted = granted
        self.attempt = {
            'id': 5, 'quiz_id': 1, 'test_title': 'Квадратные уравнения', 'student_id': STUDENT,
            'student_name': 'Ученик', 'score': 1, 'max_score': 2, 'auto_grade': None,
            'teacher_grade': grade, 'teacher_comment': comment,
            'submitted_at': datetime.datetime(2030, 1, 1), 'reviewed_at': None,
            'quiz_version': 1, 'current_version': 1, 'owner_id': TUTOR,
        }
        self.notified = []

    async def read(self, table, rid):
        if table == 'quizzes':
            return {'id': rid, 'owner_id': TUTOR, 'title': 'Квадратные уравнения'}
        if table == 'users':
            return {'id': rid, 'username': 'st', 'full_name': 'Ученик'}
        raise AssertionError(table)

    async def query(self, sql, params, **kw):
        if sql.startswith('INSERT INTO quiz_access'):
            if self.granted:
                return []
            self.granted = True
            return [{'quiz_id': params['t']}]
        if 'FROM configurations c' in sql:
            return [{'student_id': STUDENT, 'username': 'st', 'full_name': 'Ученик'}]
        if 'SELECT full_name FROM "users"' in sql:
            return [{'full_name': 'Репетиторов Тест'}]
        if 'count(*) AS n' in sql:
            return [{'n': 0}]
        if 'FROM quiz_attempts p' in sql:
            return [dict(self.attempt)]
        return []

    async def update(self, table, rid, data):
        self.attempt.update(data)

    async def create(self, table, data):
        assert table == 'notifications'
        self.notified.append(data)
        return data


def texts(db):
    return [(n['user_id'], n['type'], str(n['payload'])) for n in db.notified]


def set_access(db, enabled=True):
    dto = SetAccessDTO(actor_id=TUTOR, test_id=1, student_id=STUDENT, enabled=enabled)
    return asyncio.run(SetAccess(db=db).execute(dto))


def review(db, grade=None, comment=''):
    dto = ReviewDTO(actor_id=TUTOR, attempt_id=5, teacher_grade=grade, teacher_comment=comment)
    return asyncio.run(ReviewAttempt(db=db).execute(dto))


def test_new_access_notifies_student_once():
    db = Stub()
    set_access(db)
    [(uid, ntype, text)] = texts(db)
    assert (uid, ntype) == (STUDENT, 'test_access')
    assert 'Репетиторов Тест' in text and 'Квадратные уравнения' in text
    set_access(db)  # доступ уже открыт — повторного уведомления нет
    assert len(db.notified) == 1


def test_closing_access_is_silent():
    db = Stub(granted=True)
    set_access(db, enabled=False)
    assert db.notified == []


def test_review_notifies_with_grade():
    db = Stub()
    review(db, grade='хорошо', comment='Проверь знак')
    [(uid, ntype, text)] = texts(db)
    assert (uid, ntype) == (STUDENT, 'test_review')
    assert 'оценка «хорошо»' in text and 'комментарий' in text


def test_review_comment_only():
    db = Stub()
    review(db, comment='Посмотри задание 3')
    [(_, _, text)] = texts(db)
    assert 'оценка' not in text and 'есть комментарий' in text


def test_unchanged_review_is_silent():
    db = Stub(grade='хорошо', comment='ok')
    review(db, grade='хорошо', comment='  ok ')
    assert db.notified == []


def test_empty_review_is_silent():
    db = Stub()
    review(db)
    assert db.notified == []


def test_review_of_outdated_version_is_silent():
    db = Stub()
    db.attempt['current_version'] = 2  # тест изменён: ученик этот результат больше не видит
    review(db, grade='хорошо')
    assert db.notified == []
