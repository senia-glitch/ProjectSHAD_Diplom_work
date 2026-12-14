# Отмена переноса на передний/задний план: объекты возвращаются на прежние места в стопке.
# Запуск: pytest tests/test_board_order_undo.py -q
import pytest
from pydantic import ValidationError as SchemaError

from app.realtime.hub import Room
from app.scenarios.boards.boards import IdsOp, StrokeData

PEN = {'tool': 'pen', 'color': '#112233', 'width': 4, 'pts': [0, 0, 10, 20]}


def key(i):
    return f'key_{i:012d}'


def room_of(n):
    room = Room('b' * 20, 't', None, chat_keep=10, saved_at=None)
    for i in range(n):
        room.add_stroke(room.make_stroke(StrokeData.model_validate(dict(PEN)), key(i), 'u1'))
    return room


def snapshot(room, ids):
    """Как клиент перед переносом: выбранные снизу вверх и сосед снизу у каждого."""
    chosen, out, prev = set(ids), ([], []), None
    for k in room.strokes:
        if k in chosen:
            out[0].append(k)
            out[1].append(prev)
        prev = k
    return out


@pytest.mark.parametrize('chosen, front', [([1, 3], True), ([0, 4], False), ([0, 1, 2], True), ([4], False),
                                            ([0, 2, 4], True)])
def test_restore_returns_exact_previous_order(chosen, front):
    room = room_of(5)
    original = list(room.strokes)
    ids, after = snapshot(room, [key(i) for i in chosen])
    room.reorder(ids, front)
    assert list(room.strokes) != original or len(chosen) == 5
    moved, anchors = room.restore_order(ids, after)
    assert list(room.strokes) == original and moved == ids and anchors == after


def test_restore_survives_deleted_neighbour_and_bad_data():
    room = room_of(4)
    ids, after = snapshot(room, [key(2)])
    room.reorder(ids, True)
    room.delete([key(1)])  # прежнего соседа снизу уже нет — объект уходит в самый низ
    room.restore_order(ids, after)
    assert list(room.strokes) == [key(2), key(0), key(3)]
    # Цикл из чужих соседей не теряет объекты: они остаются на доске.
    room.restore_order([key(0), key(3)], [key(3), key(0)])
    assert sorted(room.strokes) == sorted([key(0), key(2), key(3)])


def test_restore_needs_neighbour_for_every_object():
    IdsOp.model_validate({'ids': [key(1)], 'to': 'restore', 'after': [None]})
    with pytest.raises(SchemaError):
        IdsOp.model_validate({'ids': [key(1), key(2)], 'to': 'restore', 'after': [None]})
    with pytest.raises(SchemaError):
        IdsOp.model_validate({'ids': [key(1)], 'to': 'restore'})
