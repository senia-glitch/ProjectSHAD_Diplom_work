# Картинки на доске: распознавание файла, элемент tool=image, хранение, протокол и перенос через файл доски.
# Запуск: pytest tests/test_board_images.py -q
import asyncio
import base64
import json
import struct
import zlib

import pytest
from core import ConflictError, ValidationError
from pydantic import ValidationError as SchemaError

from app.realtime.hub import Room
from app.scenarios.boards.boards import (BoardFile, StoreBoardImage, StoreImageDTO, StrokeData, StrokeDTO,
                                         _stroke_arrays)
from app.utils.images import ImageError, sniff_image

BOARD = 'b' * 20
KEY = 'img_key_12345678'


def png(w=3, h=2):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    raw = b''.join(b'\x00' + b'\xff\x00\x00' * w for _ in range(h))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def jpeg(w=640, h=480):
    app0 = b'\xff\xe0' + struct.pack('>H', 16) + b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    sof = b'\xff\xc0' + struct.pack('>HBHHB', 11, 8, h, w, 1) + b'\x01\x11\x00'
    return b'\xff\xd8' + app0 + sof + b'\xff\xd9'


def test_sniff_formats():
    assert sniff_image(png(3, 2)) == ('image/png', 3, 2)
    assert sniff_image(jpeg(640, 480)) == ('image/jpeg', 640, 480)
    assert sniff_image(b'GIF89a' + struct.pack('<HH', 10, 20) + b'\x00' * 8) == ('image/gif', 10, 20)
    vp8x = b'RIFF' + b'\x00' * 4 + b'WEBPVP8X' + b'\x0a\x00\x00\x00' + b'\x00' * 4 + \
        (99).to_bytes(3, 'little') + (49).to_bytes(3, 'little')
    assert sniff_image(vp8x) == ('image/webp', 100, 50)


@pytest.mark.parametrize('data', [b'', b'<svg xmlns="http://www.w3.org/2000/svg"/>', b'%PDF-1.4', b'\x89PNG\r\n\x1a\n'])
def test_sniff_rejects_other_files(data):
    with pytest.raises(ImageError):
        sniff_image(data)


def image_stroke(**kw):
    base = {'tool': 'image', 'color': '#000000', 'width': 1, 'pts': [0, 0, 120, 80], 'image': KEY}
    return {**base, **kw}


def test_image_stroke_rules():
    assert StrokeData.model_validate(image_stroke()).image == KEY
    for bad in (image_stroke(image=None), image_stroke(pts=[0, 0, 10, 10, 20, 20]),
                image_stroke(pts=[10, 10, 5, 20]), image_stroke(image='bad key!')):
        with pytest.raises(SchemaError):
            StrokeData.model_validate(bad)
    with pytest.raises(SchemaError):  # ключ картинки только у картинки
        StrokeData.model_validate({'tool': 'pen', 'color': '#000000', 'width': 2, 'pts': [0, 0], 'image': KEY})


def test_wire_snapshot_and_storage_carry_image_key():
    room = Room(BOARD, 't', None, chat_keep=10, saved_at=None)
    rec = room.make_stroke(StrokeDTO.model_validate({**image_stroke(), 'id': 'stroke_key_1234'}), 'stroke_key_1234', 'u1')
    room.add_stroke(rec)
    pen = room.make_stroke(StrokeData(tool='pen', color='#112233', width=3, pts=[1, 2]), 'pen_key_12345678', 'u1')
    room.add_stroke(pen)
    wire = json.loads(rec.wire())
    assert wire['image'] == KEY and wire['tool'] == 'image' and wire['pts'] == [0, 0, 120, 80]
    assert 'image' not in json.loads(pen.wire())
    snap = room.snapshot()
    assert [s.image for s in snap.strokes] == [KEY, None]
    assert _stroke_arrays(snap.strokes)['images'] == [KEY, None]


class ImagesDB:
    def __init__(self, room_left=True):
        self.room_left = room_left
        self.inserted = []

    async def query(self, sql, params=None, channel=None):
        assert sql.startswith('INSERT INTO board_images')
        self.inserted.append(params)
        return [{'image_key': params['key']}] if self.room_left else []


def store(db, data):
    return asyncio.run(StoreBoardImage(db=db).execute(
        StoreImageDTO(board_id=BOARD, author='u1', data=data, max_images=5)))


def test_store_checks_content_and_limit():
    db = ImagesDB()
    out = store(db, png(4, 3))
    assert (out.mime, out.width, out.height) == ('image/png', 4, 3)
    assert db.inserted[0]['mime'] == 'image/png' and db.inserted[0]['max'] == 5
    with pytest.raises(ValidationError):
        store(ImagesDB(), b'<html>not an image</html>')
    with pytest.raises(ConflictError):
        store(ImagesDB(room_left=False), png())


def test_board_file_accepts_embedded_images():
    url = 'data:image/png;base64,' + base64.b64encode(png()).decode()
    f = BoardFile.model_validate({'strokes': [image_stroke()], 'images': {KEY: url}})
    assert f.images[KEY] == url and f.strokes[0].image == KEY
    with pytest.raises(SchemaError):
        BoardFile.model_validate({'strokes': [], 'images': {'bad key!': url}})
