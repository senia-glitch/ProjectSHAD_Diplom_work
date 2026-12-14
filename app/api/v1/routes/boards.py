"""Внешние сценарии доски репетитора: создание, вход по ссылке и коду, совместная работа через WebSocket, загрузка файла."""
import asyncio
import base64
import binascii
import json
import logging
import math
import re
import secrets
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Path, Request, Response, WebSocket, WebSocketDisconnect
from fastbase import BaseHTTPError
from pydantic import BaseModel, Field, ValidationError, field_validator
from core import CoreError, NotFoundError, run

from app.api.access import authenticate, external_scenario
from app.api.v1.dependencies import get_current_user
from app.core import consent_gate
from app.core.board_settings import board_settings as cfg
from app.realtime.guard import EntryGuard
from app.realtime.hub import KeyedRateLimiter, LimitError, Peer, RateLimiter, SlowConsumer, hub
from app.scenarios.boards.boards import (BOARD_ID_PATTERN, CHAT_MAX_CHARS, KEY_PATTERN, AdmitDTO, BanDTO, BoardCreated,
                                  BoardFile, BoardList, ChatTextDTO, CodeDTO, CreateBoardDTO, Done, JoinedBoardList,
                                         MemberBoardDTO, OwnedBoardDTO, OwnerDTO, SetCodeDTO, StrokeDTO,
                                         UserRefDTO, LessonBoardDTO, LessonBoardRef, checked_code, author_tag,
                                         user_key, BoardIdDTO, IdsOp, ImageRefDTO, StoreImageDTO, StoredImage,
                                         ReadonlyDTO, StyleOp, TransformOp, BoardModeDTO, MemberSeenDTO)

router = APIRouter(tags=['boards'])
log = logging.getLogger('app.board')
_create_limiter = KeyedRateLimiter(cfg.creates_per_minute)
_import_limiter = KeyedRateLimiter(cfg.imports_per_minute)
_image_limiter = KeyedRateLimiter(cfg.images_per_minute)
guard = EntryGuard(cfg.handshakes_per_minute, cfg.ip_code_failures, cfg.board_code_failures,
                   cfg.code_failure_window, cfg.code_lock_seconds, cfg.global_code_failures)
_BOARD_ID = re.compile(BOARD_ID_PATTERN)
_KEY = re.compile(KEY_PATTERN)

# Коды закрытия WebSocket, которые понимает клиент.
CLOSE_BAD_CODE, CLOSE_FORBIDDEN, CLOSE_NOT_FOUND, CLOSE_LOCKED, CLOSE_KICKED, CLOSE_FULL = \
    4401, 4403, 4404, 4408, 4410, 4429
CLOSE_POLICY, CLOSE_TOO_BIG = 1008, 1009


class TooManyRequests(BaseHTTPError):
    http_status = 429
    default_code = 4290


class PayloadTooLarge(BaseHTTPError):
    http_status = 413
    default_code = 4130


class BadBoardFile(BaseHTTPError):
    http_status = 422
    default_code = 4221


class WrongCode(BaseHTTPError):
    http_status = 403
    default_code = 4031


class Banned(BaseHTTPError):
    http_status = 403
    default_code = 4032


class ViewOnly(BaseHTTPError):
    http_status = 403
    default_code = 4033


VIEW_ONLY_MESSAGE = 'Создатель доски оставил вам только просмотр'
# Всё, что меняет доску: участнику в режиме просмотра отвечаем отказом.
EDIT_KINDS = frozenset({'stroke', 'transform', 'style', 'delete', 'order', 'remove', 'clear'})


class CodeNotFound(BaseHTTPError):
    http_status = 404
    default_code = 4041


class BoardFull(BaseHTTPError):
    http_status = 409
    default_code = 4091


def _client(conn: Request | WebSocket) -> str:
    return conn.client.host if conn.client else 'unknown'


def autosave_minutes() -> int:
    """Действующий интервал автосохранения (настройка владельца) для подсказки на доске."""
    return max(1, round(hub.autosave_seconds / 60)) if hub.autosave_seconds else cfg.autosave_minutes


def limits() -> dict:
    return {'maxStrokes': cfg.max_strokes, 'maxValues': cfg.max_values, 'maxPeers': cfg.max_peers,
            'chatKeep': cfg.chat_keep, 'chatMaxChars': CHAT_MAX_CHARS, 'autosaveMinutes': autosave_minutes(),
            'maxImageBytes': cfg.max_image_bytes}


def clean_name(value: str) -> str:
    value = ' '.join(''.join(ch for ch in value if ch.isprintable()).split())[:32]
    return value or 'Гость'


# ---------------------------------------------------------------- HTTP

class CreateBody(BaseModel):
    title: str = Field(default='', max_length=120)
    code: str | None = Field(default=None, max_length=64)

    # Проверка кода — при разборе запроса: неверный код даёт 422 с понятной причиной, а не 500.
    @field_validator('code')
    @classmethod
    def _code(cls, value):
        return checked_code(value)


@router.post('/boards', status_code=201, response_model=BoardCreated)
@external_scenario('boards.create', core='boards.create')
async def create_board(body: CreateBody, request: Request, user: dict = Depends(get_current_user)):
    """Создатель получает код входа (сгенерированный или свой) только в этом ответе: сервер хранит лишь хеш."""
    if not _create_limiter.allow(_client(request)):
        raise TooManyRequests('Слишком много новых досок, попробуйте через минуту')
    return await run('boards.create', CreateBoardDTO(title=body.title, code=body.code, owner_id=user['user_id'],
                                                    author=user_key(user['user_id'])))


async def admit(ip: str, board_id: str, author: str, code: str, user_id: int | None = None):
    """
    Решение о входе с учётом защиты от перебора. Возвращает (причина отказа или None, BoardAdmit).
    Участник, уже входивший на доску, и создатель входят без кода и даже во время блокировки адреса.
    """
    wait = guard.retry_after(ip, board_id)
    result = await run('boards.admit', AdmitDTO(board_id=board_id, author=author, code='' if wait else code,
                                                user_id=user_id))
    if not result.found:
        return 'not_found', result
    if result.banned:
        return 'banned', result
    if result.lesson_only and not result.granted:
        return 'lesson_only', result
    if result.granted:
        guard.success(ip, board_id)
        return None, result
    if wait:
        return f'locked:{math.ceil(wait)}', result
    if result.code_tried:  # неудачей считается только введённый неверный код
        guard.fail(ip, board_id)
    return 'bad_code', result


@router.post('/boards/resolve')
@external_scenario('boards.resolve', core='boards.resolve')
async def resolve_board(dto: CodeDTO, request: Request, user: dict = Depends(get_current_user)):
    """Вход только по коду: код указывает на доску. Неверные коды считаются защитой от перебора."""
    ip = _client(request)
    wait = guard.retry_after(ip)
    if wait:
        raise TooManyRequests(f'Слишком много неверных кодов. Повторите через {math.ceil(wait / 60)} мин')
    result = await run('boards.resolve', dto)
    if not result.found:
        guard.fail(ip)
        raise CodeNotFound('Доска с таким кодом не найдена')
    guard.success(ip)
    return {'id': result.id, 'title': result.title}


class ImportRequest(BaseModel):
    mode: Literal['append', 'replace'] = 'append'
    name: str = Field(default='', max_length=200)
    code: str = Field(default='', max_length=64)
    board: BoardFile


def _megabytes(limit: int) -> str:
    return f'{limit / (1024 * 1024):g} МБ'


async def _read_limited(request: Request, limit: int, what: str = 'Файл') -> bytes:
    declared = request.headers.get('content-length')
    if declared and declared.isdigit() and int(declared) > limit:
        raise PayloadTooLarge(f'{what} больше {_megabytes(limit)}')
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > limit:
            raise PayloadTooLarge(f'{what} больше {_megabytes(limit)}')
    return bytes(body)


_TAG = re.compile(r'^[0-9a-f]{12}$')


async def member_target(room, board_id: str, msg: dict):
    """Участник, которым управляет создатель: по id вкладки в сети или по метке tag — и тот, кто
    сейчас не на доске. -> (ключ автора, имя) или None. Создатель доски целью быть не может."""
    peer = room.peers.get(msg.get('id')) if isinstance(msg.get('id'), str) else None
    if peer is not None:
        return None if peer.creator else (peer.author, peer.name)
    tag = msg.get('tag')
    if not isinstance(tag, str) or not _TAG.match(tag):
        return None
    for p in room.peers.values():
        if p.tag == tag:
            return None if p.creator else (p.author, p.name)
    members = await run('boards.members', BoardIdDTO(board_id=board_id))
    for m in members.items:
        if author_tag(m.author) == tag:
            return m.author, m.name or 'Участник'
    return None


async def member_list(room, board_id: str) -> list[dict]:
    """Список участников для создателя: сначала те, кто в сети, затем остальные по последнему входу."""
    members = await run('boards.members', BoardIdDTO(board_id=board_id))
    online = {p.author: p for p in room.peers.values() if not p.creator}
    items, seen = [], set()
    for m in members.items:
        p = online.get(m.author)
        items.append({'tag': author_tag(m.author), 'name': p.name if p else (m.name or 'Участник'),
                      'readonly': m.readonly, 'online': p is not None,
                      'seen': m.last_seen_at.isoformat() if m.last_seen_at else None})
        seen.add(m.author)
    for author, p in online.items():  # в сети, но записи ещё нет (гонка со входом)
        if author not in seen:
            items.insert(0, {'tag': p.tag, 'name': p.name, 'readonly': p.readonly, 'online': True, 'seen': None})
    items.sort(key=lambda i: not i['online'])
    return items


def view_only_replies(room, kind: str, msg: dict) -> list:
    """Ответ участнику в режиме просмотра на попытку изменить доску: доска не меняется,
    а клиент откатывает то, что успел показать (штрих — reject, удалённые объекты — обратно)."""
    if kind == 'stroke':
        sid = msg['stroke'].get('id') if isinstance(msg.get('stroke'), dict) else None
        if isinstance(sid, str) and _KEY.match(sid):
            return [{'t': 'reject', 'id': sid, 'message': VIEW_ONLY_MESSAGE}]
    keys = [msg.get('id')] if kind == 'remove' else msg.get('ids') if kind == 'delete' else []
    replies = []
    for key in (keys if isinstance(keys, list) else [])[:cfg.max_strokes]:
        rec = room.strokes.get(key) if isinstance(key, str) else None
        if rec is not None:
            replies.append('{"t":"stroke","from":"","stroke":%s}' % rec.wire())
    op = msg.get('op') if isinstance(msg.get('op'), str) else None
    replies.append({'t': 'error', 'message': VIEW_ONLY_MESSAGE, **({'op': op[:40]} if op else {})})
    return replies


async def _require_member(request: Request, board_id: str, user: dict, edit: bool = False) -> str:
    """Картинки доски доступны только её участникам: создателю, вошедшим по коду и участникам урока.
    edit — загрузка на доску: участнику в режиме просмотра она запрещена."""
    author = user_key(user['user_id'])
    denied, admitted = await admit(_client(request), board_id, author, '', user['user_id'])
    if denied in ('not_found', 'lesson_only'):
        raise NotFoundError('Доска не найдена')
    if denied == 'banned':
        raise Banned('Вы исключены из этой доски')
    if denied:
        raise WrongCode('Сначала войдите на доску по коду')
    if edit and admitted.readonly:
        raise ViewOnly(VIEW_ONLY_MESSAGE)
    return author


def _decode_data_url(value: str, limit: int) -> bytes:
    head, sep, payload = value.partition(',')
    if not sep or not head.startswith('data:') or not head.endswith(';base64'):
        raise BadBoardFile('Картинка в файле доски повреждена')
    if len(payload) > limit * 4 // 3 + 4:
        raise PayloadTooLarge(f'Картинка в файле больше {_megabytes(limit)}')
    try:
        return base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise BadBoardFile('Картинка в файле доски повреждена')


@router.post('/boards/{board_id}/images', status_code=201, response_model=StoredImage)
@external_scenario('boards.image_upload', core='boards.store_image')
async def upload_board_image(request: Request, board_id: str = Path(pattern=BOARD_ID_PATTERN),
                             user: dict = Depends(get_current_user)):
    """Картинка из буфера обмена или файла: тело запроса — сам файл. Ставит её на доску клиент штрихом tool=image."""
    if not _image_limiter.allow(str(user['user_id'])):
        raise TooManyRequests('Слишком много картинок подряд, подождите минуту')
    data = await _read_limited(request, cfg.max_image_bytes, 'Картинка')
    author = await _require_member(request, board_id, user, edit=True)
    return await run('boards.store_image', StoreImageDTO(board_id=board_id, author=author, data=data,
                                                         max_images=cfg.max_images))


@router.get('/boards/{board_id}/images/{key}')
@external_scenario('boards.image', core='boards.image')
async def board_image(request: Request, board_id: str = Path(pattern=BOARD_ID_PATTERN),
                      key: str = Path(pattern=KEY_PATTERN), user: dict = Depends(get_current_user)):
    await _require_member(request, board_id, user)
    image = await run('boards.image', ImageRefDTO(board_id=board_id, key=key))
    # Файл под ключом не меняется: браузер кеширует его на сутки и только для этого входа (Vary),
    # запрос без токена из кеша не получит. Тип проверен по содержимому при загрузке.
    return Response(content=image.data, media_type=image.mime, headers={
        'Cache-Control': 'private, max-age=86400',
        'Vary': 'Authorization',
        'X-Content-Type-Options': 'nosniff',
        'Content-Security-Policy': "default-src 'none'; sandbox"})


@router.post('/boards/{board_id}/import')
@external_scenario('boards.import', core='boards.admit')
async def import_board(request: Request, board_id: str = Path(pattern=BOARD_ID_PATTERN),
                       user: dict = Depends(get_current_user)):
    """Файл доски: добавить к содержимому или заменить его. Участники видят результат сразу."""
    ip = _client(request)
    if not _import_limiter.allow(ip):
        raise TooManyRequests('Слишком много загрузок, попробуйте через минуту')
    body = await _read_limited(request, cfg.max_import_bytes)
    try:
        req = ImportRequest.model_validate_json(body)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        where = '.'.join(str(p) for p in first.get('loc', ()))
        raise BadBoardFile(f'Файл доски не распознан ({where or "формат"})')
    author = user_key(user['user_id'])
    denied, admitted = await admit(ip, board_id, author, req.code, user['user_id'])
    if denied == 'not_found':
        raise NotFoundError('Доска не найдена')
    if denied == 'banned':
        raise Banned('Вы исключены из этой доски')
    if denied == 'lesson_only':
        raise NotFoundError('Доска не найдена')
    if denied == 'bad_code':
        raise WrongCode('Неверный код доски')
    if denied:
        raise TooManyRequests('Слишком много неверных кодов, попробуйте позже')
    if admitted.readonly:
        raise ViewOnly(VIEW_ONLY_MESSAGE)

    # Картинки из файла получают новые ключи на этой доске. Картинка без файла остаётся,
    # только если она уже есть на этой доске (файл выгружен отсюда же), иначе пропускается.
    used = {s.image for s in req.board.strokes if s.image}
    renamed = {}
    for old_key in sorted(used & req.board.images.keys()):
        data = _decode_data_url(req.board.images[old_key], cfg.max_image_bytes)
        stored = await run('boards.store_image', StoreImageDTO(board_id=board_id, author=author, data=data,
                                                               max_images=cfg.max_images))
        renamed[old_key] = stored.key
    known = set((await run('boards.image_keys', BoardIdDTO(board_id=board_id))).keys) if used - renamed.keys() else set()
    strokes = []
    for s in req.board.strokes:
        if s.image:
            if s.image in renamed:
                s = s.model_copy(update={'image': renamed[s.image]})
            elif s.image not in known:
                continue
        strokes.append(s)

    room = await hub.open(board_id)
    try:
        replace = req.mode == 'replace'
        records = [room.make_stroke(s, secrets.token_urlsafe(15), author) for s in strokes]
        values = sum(r.values for r in records)
        if replace:
            if len(records) > cfg.max_strokes or values > cfg.max_values:
                raise BoardFull('Файл не помещается в лимит доски')
            room.clear()
        else:
            try:
                room.check_capacity(len(records), values, cfg.max_strokes, cfg.max_values)
            except LimitError:
                raise BoardFull('Файл не помещается на доску: очистите её или замените содержимое')
        for rec in records:
            room.add_stroke(rec)
        # Без await между изменением и рассылкой: порядок событий у всех одинаковый.
        room.broadcast('{"t":"import","replace":%s,"by":%s,"strokes":[%s]}' % (
            'true' if replace else 'false', json.dumps(clean_name(req.name), ensure_ascii=False),
            ','.join(r.wire() for r in records)))
    finally:
        hub.release(room)
    return {'imported': len(records), 'replace': replace}


# ---------------------------------------------------------------- WebSocket

class HelloMsg(BaseModel):
    """Первое сообщение сокета: токен доступа платформы (не в URL) и, при первом входе, код доски."""
    t: Literal['hello']
    token: str = Field(min_length=10, max_length=4096)
    code: str = Field(default='', max_length=64)


def origin_allowed(ws: WebSocket) -> bool:
    origin = ws.headers.get('origin')
    if origin is None:  # не браузер (скрипт, тест): cookie-сессий нет, подделывать нечего
        return True
    origin = origin.rstrip('/').lower()
    if cfg.allowed_origins:
        return origin in cfg.allowed_origins
    return urlsplit(origin).netloc == ws.headers.get('host', '').lower()


async def _sender(peer: Peer):
    try:
        while True:
            await peer.ws.send_text(await peer.queue.get())
    except Exception:
        peer.closed = True
        try:
            await peer.ws.close(code=1011)
        except Exception:
            pass


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) \
        and abs(value) <= 1_000_000


async def _deny(ws: WebSocket, reason: str):
    if reason.startswith('locked:'):
        await ws.close(code=CLOSE_LOCKED, reason='retry:' + reason.split(':', 1)[1])
    elif reason == 'not_found':
        await ws.close(code=CLOSE_NOT_FOUND, reason='board not found')
    elif reason == 'banned':
        await ws.close(code=CLOSE_KICKED, reason='banned')
    elif reason == 'lesson_only':
        await ws.close(code=CLOSE_FORBIDDEN, reason='lesson only')
    else:
        await ws.close(code=CLOSE_BAD_CODE, reason='bad code')


@router.websocket('/boards/{board_id}/ws')
@external_scenario('boards.live', core='boards.admit')
async def board_socket(ws: WebSocket, board_id: str):
    if not origin_allowed(ws):
        await ws.close(code=CLOSE_FORBIDDEN)  # до accept: клиент получает отказ рукопожатия
        return
    # Браузер видит свой код закрытия только после accept; до accept он получает лишь 1006.
    await ws.accept()
    ip = _client(ws)
    if not guard.allow_handshake(ip):
        await ws.close(code=CLOSE_LOCKED, reason='retry:60')
        return
    try:
        hello = HelloMsg.model_validate_json(await asyncio.wait_for(ws.receive_text(), timeout=10))
    except (asyncio.TimeoutError, ValidationError, WebSocketDisconnect, ValueError):
        await ws.close(code=CLOSE_POLICY, reason='hello expected')
        return
    policy = ws.app.state.access_policy
    try:
        principal = authenticate('Bearer ' + hello.token, policy)
    except CoreError:
        principal = None
    if principal is None or 'boards.live' not in policy.get(principal['role'], ()):
        await ws.close(code=CLOSE_FORBIDDEN, reason='login required')
        return
    try:
        await consent_gate.ensure(principal, 'boards.live')
    except CoreError:
        await ws.close(code=CLOSE_FORBIDDEN, reason='consent required')
        return
    who = await run('boards.user_name', UserRefDTO(user_id=principal['user_id']))
    if not who.found:
        await ws.close(code=CLOSE_FORBIDDEN, reason='login required')
        return
    author = user_key(principal['user_id'])
    if not _BOARD_ID.match(board_id):
        await _deny(ws, 'not_found')
        return
    denied, admitted = await admit(ip, board_id, author, hello.code, principal['user_id'])
    if denied:
        await _deny(ws, denied)
        return

    if admitted.via != 'creator':
        try:  # имя и время входа — для списка участников у создателя; без них доска всё равно работает
            await run('boards.member_seen', MemberSeenDTO(board_id=board_id, author=author,
                                                          user_id=principal['user_id']))
        except Exception:
            log.exception('board member_seen failed')
    room = await hub.open(board_id)
    try:
        if len(room.peers) >= cfg.max_peers:
            await ws.close(code=CLOSE_FULL, reason='board is full')
            return
        peer = Peer(ws=ws, author=author, tag=author_tag(author), name=clean_name(who.name),
                    color=room.next_color(), queue=asyncio.Queue(maxsize=cfg.send_queue),
                    creator=room.creator_key == author, user_id=principal['user_id'],
                    readonly=admitted.member_readonly and room.creator_key != author)
        hub.join(room, peer)
        peer.send(room.init_message(peer, limits()))
    finally:
        hub.release(room)
    sender = asyncio.create_task(_sender(peer))
    limiter = RateLimiter(cfg.messages_per_second, cfg.messages_per_second * 4)
    chat_limiter = RateLimiter(1, 5)  # чат: в среднем сообщение в секунду, короткая серия до пяти

    # Все изменения доски синхронны (память процесса): между изменением и рассылкой нет await,
    # поэтому порядок событий у всех участников одинаковый без блокировок.
    try:
        while not peer.closed:
            text = await ws.receive_text()
            if len(text) > cfg.max_message_bytes:
                await ws.close(code=CLOSE_TOO_BIG, reason='message too big')
                break
            if not limiter.allow():
                await ws.close(code=CLOSE_POLICY, reason='rate limit')
                break
            try:
                msg = json.loads(text)
                kind = msg.get('t') if isinstance(msg, dict) else None
            except ValueError:
                kind = None

            try:
                if kind in EDIT_KINDS and room.view_only(peer):
                    for reply in view_only_replies(room, kind, msg):
                        peer.send(reply)
                    continue

                if kind == 'cursor':
                    x, y = msg.get('x'), msg.get('y')
                    if x is None:
                        room.cursors[peer.id] = None
                    elif _finite(x) and _finite(y):
                        room.cursors[peer.id] = [round(x, 1), round(y, 1)]

                elif kind == 'stroke':
                    stroke = StrokeDTO.model_validate(msg.get('stroke'))
                    existing = room.strokes.get(stroke.id)
                    if existing is not None:
                        if existing.author == peer.author:  # повтор после переподключения: подтверждаем
                            peer.send('{"t":"stroke","from":"%s","stroke":%s}' % (peer.id, existing.wire()))
                        continue
                    rec = room.make_stroke(stroke, stroke.id, peer.author)
                    try:
                        room.check_capacity(1, rec.values, cfg.max_strokes, cfg.max_values)
                    except LimitError as exc:
                        peer.send({'t': 'reject', 'id': stroke.id, 'message': str(exc)})
                        continue
                    room.add_stroke(rec)
                    room.broadcast('{"t":"stroke","from":"%s","stroke":%s}' % (peer.id, rec.wire()))

                elif kind == 'transform':
                    op = TransformOp.model_validate(msg)
                    try:
                        moved = room.transform(op.ids, op.sx, op.sy, op.tx, op.ty)
                    except LimitError as exc:
                        peer.send({'t': 'error', 'message': str(exc), 'op': op.op})
                        continue
                    # Отправителю — тоже: он применяет правку по подтверждению, порядок у всех один.
                    room.broadcast({'t': 'transform', 'ids': moved, 'sx': op.sx, 'sy': op.sy, 'tx': op.tx,
                                    'ty': op.ty, 'op': op.op, 'from': peer.id})

                elif kind == 'style':
                    applied = room.restyle(StyleOp.model_validate(msg).items)
                    if applied:
                        room.broadcast({'t': 'style', 'items': applied, 'from': peer.id})

                elif kind == 'delete':
                    removed = room.delete(IdsOp.model_validate(msg).ids)
                    if removed:
                        room.broadcast({'t': 'delete', 'ids': removed, 'from': peer.id})

                elif kind == 'order':
                    op = IdsOp.model_validate(msg)
                    if op.to is None:
                        peer.send({'t': 'error', 'message': 'Некорректные данные'})
                        continue
                    if op.to == 'restore':
                        moved, after = room.restore_order(op.ids, op.after)
                        if moved:
                            room.broadcast({'t': 'order', 'ids': moved, 'to': 'restore', 'after': after,
                                            'from': peer.id})
                        continue
                    moved = room.reorder(op.ids, op.to == 'front')
                    if moved:
                        room.broadcast({'t': 'order', 'ids': moved, 'to': op.to, 'from': peer.id})

                elif kind == 'remove':
                    key = msg.get('id')
                    if isinstance(key, str) and _KEY.match(key) and room.remove_stroke(key, peer.author):
                        room.broadcast({'t': 'remove', 'id': key, 'from': peer.id})

                elif kind == 'clear':
                    room.clear()
                    room.broadcast({'t': 'clear', 'by': peer.name, 'from': peer.id})

                elif kind == 'chat':
                    if not chat_limiter.allow():
                        peer.send({'t': 'error', 'message': 'Слишком часто: подождите секунду'})
                        continue
                    text_dto = ChatTextDTO(text=msg.get('text'))
                    rec = room.add_chat(peer, text_dto.text)
                    room.broadcast({'t': 'chat', 'message': rec.public()})

                elif kind == 'setcode':
                    if not peer.creator:
                        peer.send({'t': 'error', 'message': 'Код меняет только создатель доски'})
                        continue
                    new = await run('boards.set_code', SetCodeDTO(board_id=board_id, code=msg.get('code') or None))
                    peer.send({'t': 'code', 'code': new.code})

                elif kind == 'kick':
                    if not peer.creator:
                        peer.send({'t': 'error', 'message': 'Исключать участников может только создатель доски'})
                        continue
                    target = await member_target(room, board_id, msg)
                    if target is None or target[0] == peer.author:
                        peer.send({'t': 'error', 'message': 'Этого участника нельзя исключить'})
                        continue
                    author, name = target
                    await run('boards.ban', BanDTO(board_id=board_id, author=author))
                    # Все вкладки исключённого: тот же ключ автора.
                    for other in [p for p in room.peers.values() if p.author == author]:
                        await hub.kick(room, other)
                    if room.lesson:  # у доски урока кода нет: вход закрывает запись об исключении
                        peer.send({'t': 'code', 'code': None, 'kicked': name})
                    else:
                        new = await run('boards.set_code', SetCodeDTO(board_id=board_id))
                        peer.send({'t': 'code', 'code': new.code, 'kicked': name})
                    peer.send({'t': 'members', 'items': await member_list(room, board_id)})

                elif kind == 'readonly':
                    on = msg.get('on')
                    if not peer.creator:
                        peer.send({'t': 'error', 'message': 'Права участников меняет только создатель доски'})
                        continue
                    target = await member_target(room, board_id, msg)
                    if target is None or target[0] == peer.author or not isinstance(on, bool):
                        peer.send({'t': 'error', 'message': 'Этому участнику права изменить нельзя'})
                        continue
                    author, name = target
                    await run('boards.set_readonly', ReadonlyDTO(board_id=board_id, author=author, readonly=on))
                    # Все вкладки участника (один ключ автора) — сразу; в базе — для следующих входов.
                    same = [p for p in room.peers.values() if p.author == author]
                    for other in same:
                        other.readonly = on
                    room.broadcast({'t': 'readonly', 'ids': [p.id for p in same], 'tag': author_tag(author),
                                    'name': name, 'on': on, 'by': peer.name})

                elif kind == 'members':
                    if not peer.creator:
                        peer.send({'t': 'error', 'message': 'Список участников видит только создатель доски'})
                        continue
                    peer.send({'t': 'members', 'items': await member_list(room, board_id)})

                elif kind == 'mode':
                    if not peer.creator:
                        peer.send({'t': 'error', 'message': 'Режим доски меняет только её создатель'})
                        continue
                    lock, new_ro = msg.get('lock'), msg.get('newReadonly')
                    if not isinstance(lock, (bool, type(None))) or not isinstance(new_ro, (bool, type(None))):
                        peer.send({'t': 'error', 'message': 'Некорректные данные'})
                        continue
                    mode = await run('boards.set_mode', BoardModeDTO(board_id=board_id, edit_lock=lock,
                                                                     new_readonly=new_ro))
                    changed = room.edit_lock != mode.edit_lock
                    room.edit_lock, room.new_readonly = mode.edit_lock, mode.new_readonly
                    room.broadcast({'t': 'mode', **room.mode(), 'by': peer.name, 'lockChanged': changed})

                elif kind == 'ping':
                    peer.send({'t': 'pong'})

                else:
                    peer.send({'t': 'error', 'message': 'Неизвестное сообщение'})
            except ValidationError:
                peer.send({'t': 'error', 'message': 'Некорректные данные'})
            except CoreError as exc:
                peer.send({'t': 'error', 'message': str(exc) or 'Ошибка операции'})
            except (WebSocketDisconnect, SlowConsumer):
                raise
            except Exception:
                log.exception('board message failed')
                peer.send({'t': 'error', 'message': 'Операция не выполнена, повторите позже'})
    except (WebSocketDisconnect, SlowConsumer):
        pass
    except Exception:
        log.exception('board socket failed')
        try:
            await ws.close(code=1011)
        except Exception:
            pass
    finally:
        peer.closed = True
        sender.cancel()
        hub.leave(room, peer)


# ---------------------------------------------------------------- списки досок

@router.get('/boards/mine', response_model=BoardList)
@external_scenario('boards.list_own', core='boards.list_own')
async def my_boards(user: dict = Depends(get_current_user)):
    return await run('boards.list_own', OwnerDTO(owner_id=user['user_id']))


@router.get('/boards/joined', response_model=JoinedBoardList)
@external_scenario('boards.list_joined', core='boards.list_joined')
async def joined_boards(user: dict = Depends(get_current_user)):
    return await run('boards.list_joined', MemberBoardDTO(author=user_key(user['user_id'])))


@router.delete('/boards/{board_id}', response_model=Done)
@external_scenario('boards.delete', core='boards.delete')
async def delete_board(board_id: str = Path(pattern=BOARD_ID_PATTERN), user: dict = Depends(get_current_user)):
    result = await run('boards.delete', OwnedBoardDTO(owner_id=user['user_id'], board_id=board_id))
    room = hub.rooms.get(board_id)
    if room is not None:
        for peer in list(room.peers.values()):
            await hub.kick(room, peer)
    return result


@router.post('/boards/lesson/{lesson_id}', response_model=LessonBoardRef)
@external_scenario('boards.lesson_board', core='boards.lesson_board')
async def lesson_board(lesson_id: int = Path(gt=0), user: dict = Depends(get_current_user)):
    """Доска урока: создаётся при первом открытии; входят репетитор урока и записанные ученики."""
    return await run('boards.lesson_board', LessonBoardDTO(lesson_id=lesson_id, user_id=user['user_id']))
