"""Распознавание картинок по содержимому: формат и размер в пикселях без сторонних библиотек.

Тип файла определяется по сигнатуре, а не по заголовку запроса: сервер отдаёт картинку
только с проверенным типом (PNG, JPEG, GIF, WebP).
"""
import struct


class ImageError(ValueError):
    pass


def _png(data: bytes):
    if len(data) < 24 or data[12:16] != b'IHDR':
        raise ImageError('Повреждённый PNG')
    return struct.unpack('>II', data[16:24])


def _gif(data: bytes):
    if len(data) < 10:
        raise ImageError('Повреждённый GIF')
    return struct.unpack('<HH', data[6:10])


def _jpeg(data: bytes):
    i, n = 2, len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            raise ImageError('Повреждённый JPEG')
        marker = data[i + 1]
        if marker == 0xFF:  # заполняющие байты
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:  # маркеры без длины
            i += 2
            continue
        length = struct.unpack('>H', data[i + 2:i + 4])[0]
        # SOF0–SOF15, кроме DHT (C4), JPG (C8) и DAC (CC): в них высота и ширина кадра.
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            if i + 9 > n:
                break
            h, w = struct.unpack('>HH', data[i + 5:i + 9])
            return w, h
        i += 2 + length
    raise ImageError('Повреждённый JPEG')


def _webp(data: bytes):
    if len(data) < 30:
        raise ImageError('Повреждённый WebP')
    chunk = data[12:16]
    if chunk == b'VP8 ':
        w, h = struct.unpack('<HH', data[26:30])
        return w & 0x3FFF, h & 0x3FFF
    if chunk == b'VP8L':
        b = data[21:25]
        w = 1 + (((b[1] & 0x3F) << 8) | b[0])
        h = 1 + (((b[3] & 0x0F) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
        return w, h
    if chunk == b'VP8X':
        w = 1 + int.from_bytes(data[24:27], 'little')
        h = 1 + int.from_bytes(data[27:30], 'little')
        return w, h
    raise ImageError('Повреждённый WebP')


def sniff_image(data: bytes) -> tuple[str, int, int]:
    """(mime, ширина, высота) или ImageError, если это не PNG/JPEG/GIF/WebP."""
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        mime, (w, h) = 'image/png', _png(data)
    elif data.startswith(b'\xff\xd8\xff'):
        mime, (w, h) = 'image/jpeg', _jpeg(data)
    elif data[:6] in (b'GIF87a', b'GIF89a'):
        mime, (w, h) = 'image/gif', _gif(data)
    elif data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        mime, (w, h) = 'image/webp', _webp(data)
    else:
        raise ImageError('Поддерживаются картинки PNG, JPEG, GIF и WebP')
    if not (0 < w <= 20000 and 0 < h <= 20000):
        raise ImageError('Неверный размер картинки')
    return mime, w, h
