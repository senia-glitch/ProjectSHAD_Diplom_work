# Режим «Только просмотр»: создатель доски запрещает участнику любые правки, просмотр остаётся.
# Запуск: pytest tests/test_board_readonly.py -q
import asyncio
import json

from app.api.v1.routes.boards import EDIT_KINDS, VIEW_ONLY_MESSAGE, view_only_replies
from app.realtime.hub import Peer, Room
from app.scenarios.boards.boards import (AdmitDTO, AdmitToBoard, ReadonlyDTO, SetMemberReadonly, StrokeData,
                                         user_key)

BOARD = 'b' * 22
TUTOR, STUDENT = user_key(5), user_key(6)


class MembersDB:
    """Доска по коду: создатель — TUTOR; у STUDENT есть запись участника с флагом readonly."""

    def __init__(self, readonly):
        self.readonly = readonly
        self.writes = []

    async def query(self, sql, params=None, channel=None):
        if 'FROM boards b' in sql and 'LEFT JOIN board_members' in sql:
            member = params['author'] == STUDENT
            return [{'title': 'Дроби', 'code_lookup': 'x' * 64, 'creator_key': TUTOR, 'lesson_id': None,
                     'banned': False if member else None, 'readonly': self.readonly if member else None}]
        self.writes.append((sql, params, channel))
        return [{'?column?': 1}]


def admit(db, author):
    return asyncio.run(AdmitToBoard(db=db).execute(AdmitDTO(board_id=BOARD, author=author)))


def test_admit_reports_view_only_member():
    ro = admit(MembersDB(readonly=True), STUDENT)
    assert ro.granted and ro.via == 'member' and ro.readonly
    assert not admit(MembersDB(readonly=False), STUDENT).readonly


def test_creator_is_never_view_only():
    creator = admit(MembersDB(readonly=True), TUTOR)
    assert creator.granted and creator.via == 'creator' and not creator.readonly


def test_set_readonly_upserts_member_flag():
    db = MembersDB(readonly=False)
    asyncio.run(SetMemberReadonly(db=db).execute(ReadonlyDTO(board_id=BOARD, author=STUDENT, readonly=True)))
    sql, params, channel = db.writes[0]
    assert sql.startswith('INSERT INTO board_members') and 'DO UPDATE SET readonly = EXCLUDED.readonly' in sql
    assert params == {'id': BOARD, 'author': STUDENT, 'readonly': True} and channel == 'write'


def test_peer_list_shows_view_only_flag():
    peer = Peer(ws=None, author=STUDENT, tag='t', name='Илья', color='#fff', queue=asyncio.Queue(), readonly=True)
    assert peer.public()['readonly'] is True


def test_every_board_change_is_an_edit_kind():
    # Всё, что меняет доску по WebSocket; курсор, чат и пинг — не правки.
    assert EDIT_KINDS == {'stroke', 'transform', 'style', 'delete', 'order', 'remove', 'clear'}
    assert not EDIT_KINDS & {'cursor', 'chat', 'ping', 'readonly', 'kick', 'setcode'}


def room_with_stroke():
    room = Room(BOARD, 't', TUTOR, chat_keep=10, saved_at=None)
    data = StrokeData.model_validate({'tool': 'pen', 'color': '#112233', 'width': 4, 'pts': [0, 0, 5, 5]})
    room.add_stroke(room.make_stroke(data, 'key_000000000000', TUTOR))
    return room


def test_view_only_replies_roll_back_client():
    room = room_with_stroke()
    assert view_only_replies(room, 'stroke', {'stroke': {'id': 'new_key_00000001'}}) == [
        {'t': 'reject', 'id': 'new_key_00000001', 'message': VIEW_ONLY_MESSAGE}]
    # Удалённый на клиенте объект возвращается ему, доска не меняется.
    replies = view_only_replies(room, 'delete', {'ids': ['key_000000000000', 'missing_key_0001']})
    assert json.loads(replies[0])['stroke']['id'] == 'key_000000000000'
    assert replies[-1] == {'t': 'error', 'message': VIEW_ONLY_MESSAGE}
    assert 'key_000000000000' in room.strokes
    # Перемещение: ошибка с номером операции — клиент снимает предпросмотр.
    assert view_only_replies(room, 'transform', {'op': 'abc0'}) == [
        {'t': 'error', 'message': VIEW_ONLY_MESSAGE, 'op': 'abc0'}]
