# Объекты доски: прозрачность, надписи и правки выделения (перемещение, масштаб, вид, удаление, порядок).
# Запуск: pytest tests/test_board_objects.py -q
import json

import pytest
from pydantic import ValidationError as SchemaError

from app.realtime.hub import LimitError, Room, round_coord
from app.scenarios.boards.boards import IdsOp, StrokeData, StyleItem, StyleOp, TransformOp, _stroke_arrays


def room_with(*strokes):
    room = Room('b' * 20, 't', None, chat_keep=10, saved_at=None)
    for i, data in enumerate(strokes):
        key = f'key_{i:012d}'
        author = data.pop('author', 'u1')
        room.add_stroke(room.make_stroke(StrokeData.model_validate(data), key, author))
    return room


PEN = {'tool': 'pen', 'color': '#112233', 'width': 4, 'pts': [0, 0, 10, 20]}
TEXT = {'tool': 'text', 'color': '#e5484d', 'width': 1, 'pts': [0, 0, 100, 25], 'text': 'Дроби', 'opacity': 60}
IMAGE = {'tool': 'image', 'color': '#000000', 'width': 1, 'pts': [0, 0, 50, 50], 'image': 'img_key_12345678'}
ERASER = {'tool': 'eraser', 'color': '#000000', 'width': 20, 'pts': [5, 5]}


def wire(room, i):
    return json.loads(room.strokes[f'key_{i:012d}'].wire())


def test_round_coord_matches_client_formula():
    # Клиент: Math.floor(v * 10 + 0.5) / 10 — половины округляются вверх, в том числе у отрицательных.
    assert [round_coord(v) for v in (1.25, -1.25, 2.04, -0.05, 3.0)] == [1.3, -1.2, 2.0, 0.0, 3.0]


def test_text_and_opacity_rules():
    s = StrokeData.model_validate({**TEXT, 'text': '  первая\tстрока  \r\nвторая\u0007\n\n'})
    assert s.text == '  первая    строка\nвторая' and s.opacity == 60
    for bad in ({**TEXT, 'text': '   \n '}, {**TEXT, 'pts': [0, 0, 10]}, {**TEXT, 'text': 'x' * 2001},
                {**PEN, 'text': 'нельзя'}, {**PEN, 'opacity': 3}, {**PEN, 'opacity': 101}):
        with pytest.raises(SchemaError):
            StrokeData.model_validate(bad)


def test_wire_and_snapshot_carry_opacity_and_text():
    room = room_with(dict(PEN), dict(TEXT))
    assert 'opacity' not in wire(room, 0) and 'text' not in wire(room, 0)
    assert wire(room, 1)['opacity'] == 60 and wire(room, 1)['text'] == 'Дроби'
    arrays = _stroke_arrays(room.snapshot().strokes)
    assert arrays['opacities'] == [100, 60] and arrays['texts'] == [None, 'Дроби']


def test_transform_moves_and_scales_any_author():
    room = room_with(dict(PEN, author='other'), dict(IMAGE))
    moved = room.transform(['key_000000000000', 'key_000000000001', 'missing_key_0001'], 2, 0.5, 10, -3)
    assert moved == ['key_000000000000', 'key_000000000001']
    assert wire(room, 0)['pts'] == [10.0, -3.0, 30.0, 7.0]
    assert wire(room, 1)['pts'] == [10.0, -3.0, 110.0, 22.0]
    assert room.dirty


def test_transform_is_all_or_nothing():
    room = room_with(dict(PEN), dict(IMAGE))
    with pytest.raises(LimitError):
        room.transform(['key_000000000000', 'key_000000000001'], 1, 1, 999_995, 0)
    assert wire(room, 0)['pts'] == [0.0, 0.0, 10.0, 20.0]


def test_restyle_applies_only_fitting_fields():
    room = room_with(dict(PEN), dict(IMAGE), dict(TEXT), dict(ERASER))
    items = StyleOp.model_validate({'items': [
        {'id': 'key_000000000000', 'opacity': 40, 'color': '#AABBCC', 'width': 9},
        {'id': 'key_000000000001', 'opacity': 50, 'color': '#aabbcc', 'width': 9},
        {'id': 'key_000000000002', 'text': 'Новый\nтекст', 'pts': [0, 0, 80, 50], 'width': 9},
        {'id': 'key_000000000003', 'opacity': 20},
    ]}).items
    applied = room.restyle(items)
    assert applied == [
        {'id': 'key_000000000000', 'opacity': 40, 'color': '#aabbcc', 'width': 9},
        {'id': 'key_000000000001', 'opacity': 50},
        {'id': 'key_000000000002', 'text': 'Новый\nтекст', 'pts': [0.0, 0.0, 80.0, 50.0]},
    ]
    assert wire(room, 2)['text'] == 'Новый\nтекст' and wire(room, 2)['pts'] == [0.0, 0.0, 80.0, 50.0]
    assert 'opacity' not in wire(room, 3)  # ластик всегда непрозрачный


def test_style_item_validation():
    with pytest.raises(SchemaError):
        StyleItem.model_validate({'id': 'key_000000000000', 'text': 'без рамки'})
    with pytest.raises(SchemaError):
        StyleItem.model_validate({'id': 'key_000000000000', 'text': 'x', 'pts': [10, 0, 5, 5]})
    with pytest.raises(SchemaError):
        TransformOp.model_validate({'ids': ['key_000000000000'], 'sx': -1, 'sy': 1, 'tx': 0, 'ty': 0})
    with pytest.raises(SchemaError):
        IdsOp.model_validate({'ids': ['k' * 10] * 2001})


def test_delete_and_reorder():
    room = room_with(dict(PEN, author='other'), dict(IMAGE), dict(TEXT))
    keys = list(room.strokes)
    assert room.reorder([keys[0]], front=True) == [keys[0]]
    assert list(room.strokes) == [keys[1], keys[2], keys[0]]
    assert room.reorder([keys[2], keys[0]], front=False) == [keys[2], keys[0]]
    assert [s.key for s in room.snapshot().strokes] == [keys[2], keys[0], keys[1]]
    values = room.values
    assert room.delete([keys[0], 'missing_key_0001']) == [keys[0]]
    assert keys[0] not in room.strokes and room.values == values - 4
