# Режимы доски: «Редактирую только я», «новые участники — только просмотр», участники не в сети.
# Запуск: pytest tests/test_board_modes.py -q
import asyncio
from datetime import datetime, timezone

from app.api.v1.routes import boards as routes
from app.realtime.hub import Peer, Room
from app.scenarios.boards.boards import (AdmitDTO, AdmitToBoard, BoardMemberInfo, BoardMemberList, BoardModeDTO,
                                         SetBoardMode, author_tag, user_key)

BOARD = 'b' * 22
TUTOR, STUDENT, NEWBIE = user_key(5), user_key(6), user_key(7)


class ModeDB:
    """Доска по коду: у STUDENT есть запись участника, NEWBIE входит впервые (по коду)."""

    def __init__(self, lock=False, new_readonly=False, readonly=False):
        self.lock, self.new_readonly, self.readonly = lock, new_readonly, readonly
        self.writes = []

    async def query(self, sql, params=None, channel=None):
        if 'FROM boards b' in sql and 'LEFT JOIN board_members' in sql:
            member = params['author'] == STUDENT
            return [{'title': 'Дроби', 'code_lookup': 'x' * 64, 'creator_key': TUTOR, 'lesson_id': None,
                     'edit_lock': self.lock, 'new_readonly': self.new_readonly,
                     'banned': False if member else None, 'readonly': self.readonly if member else None}]
        self.writes.append((sql, params))
        if sql.startswith('UPDATE boards SET edit_lock'):
            return [{'edit_lock': params['lock'] if params['lock'] is not None else self.lock,
                     'new_readonly': params['newro'] if params['newro'] is not None else self.new_readonly}]
        return [{'?column?': 1}]


def admit(db, author, code=''):
    return asyncio.run(AdmitToBoard(db=db).execute(AdmitDTO(board_id=BOARD, author=author, code=code)))


def test_edit_lock_makes_members_view_only_but_keeps_their_own_flag():
    member = admit(ModeDB(lock=True), STUDENT)
    assert member.granted and member.readonly and not member.member_readonly
    assert not admit(ModeDB(lock=True), TUTOR).readonly  # создатель правит всегда


def test_new_member_enters_view_only_when_board_says_so(monkeypatch):
    monkeypatch.setattr('app.scenarios.boards.boards.code_lookup', lambda code: 'x' * 64)
    db = ModeDB(new_readonly=True)
    newbie = admit(db, NEWBIE, code='ABCDEF')
    assert newbie.granted and newbie.via == 'code' and newbie.readonly and newbie.member_readonly
    insert = [p for sql, p in db.writes if sql.startswith('INSERT INTO board_members')][0]
    assert insert['readonly'] is True
    # Уже входивший участник сохраняет своё право: правило касается только новых.
    assert not admit(ModeDB(new_readonly=True, readonly=False), STUDENT).readonly


def test_set_mode_changes_only_given_flags():
    db = ModeDB(lock=False, new_readonly=True)
    mode = asyncio.run(SetBoardMode(db=db).execute(BoardModeDTO(board_id=BOARD, edit_lock=True)))
    assert mode.edit_lock and mode.new_readonly
    assert db.writes[0][1] == {'id': BOARD, 'lock': True, 'newro': None}


def peer(author, name, creator=False, readonly=False):
    return Peer(ws=None, author=author, tag=author_tag(author), name=name, color='#fff', queue=asyncio.Queue(),
                creator=creator, readonly=readonly)


def room_with(*peers):
    room = Room(BOARD, 'Дроби', TUTOR, chat_keep=10, saved_at=None)
    for p in peers:
        room.peers[p.id] = p
    return room


def test_room_view_only_combines_lock_and_own_flag():
    tutor, student = peer(TUTOR, 'Анна', creator=True), peer(STUDENT, 'Илья')
    room = room_with(tutor, student)
    assert not room.view_only(student)
    room.edit_lock = True
    assert room.view_only(student) and not room.view_only(tutor)
    assert '"mode":{"lock":true,"newReadonly":false}' in room.init_message(student, {})


def fake_members(monkeypatch, items):
    async def run(name, dto):
        assert name == 'boards.members'
        return BoardMemberList(items=items)
    monkeypatch.setattr(routes, 'run', run)


def test_offline_member_is_found_by_tag(monkeypatch):
    fake_members(monkeypatch, [BoardMemberInfo(author=NEWBIE, name='Пётр', readonly=True)])
    room = room_with(peer(TUTOR, 'Анна', creator=True))
    assert asyncio.run(routes.member_target(room, BOARD, {'tag': author_tag(NEWBIE)})) == (NEWBIE, 'Пётр')
    assert asyncio.run(routes.member_target(room, BOARD, {'tag': author_tag(TUTOR)})) is None
    assert asyncio.run(routes.member_target(room, BOARD, {'tag': 'not-a-tag'})) is None


def test_member_list_puts_online_first(monkeypatch):
    seen = datetime(2026, 12, 14, 10, tzinfo=timezone.utc)
    fake_members(monkeypatch, [BoardMemberInfo(author=NEWBIE, name='Пётр', readonly=True, last_seen_at=seen),
                               BoardMemberInfo(author=STUDENT, name='Илья', readonly=False)])
    room = room_with(peer(TUTOR, 'Анна', creator=True), peer(STUDENT, 'Илья'))
    items = asyncio.run(routes.member_list(room, BOARD))
    assert [(i['name'], i['online'], i['readonly']) for i in items] == [('Илья', True, False), ('Пётр', False, True)]
    assert items[1]['seen'].startswith('2026-12-14') and 'author' not in items[0]
