"""Отправка писем (восстановление пароля).

Настройки — переменные окружения:
- SHAD_PUBLIC_URL — адрес сайта для ссылок в письмах (https://example.ru). Берётся только из настроек,
  не из заголовков запроса: иначе ссылку восстановления можно подменить чужим адресом.
- SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD, SMTP_SECURITY (starttls | ssl | none), MAIL_FROM.
- MAIL_OUTBOX — папка: письма сохраняются в неё файлами .eml вместо отправки (локальная разработка).
Без адреса сайта или без способа доставки почта выключена, и восстановление пароля не предлагается.
"""
import asyncio
import logging
import os
import smtplib
import ssl
import time
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

log = logging.getLogger('app.mail')


class MailSettings:
    def __init__(self, env=os.environ):
        self.public_url = (env.get('SHAD_PUBLIC_URL') or '').strip().rstrip('/')
        self.host = (env.get('SMTP_HOST') or '').strip()
        self.port = int(env.get('SMTP_PORT') or 587)
        self.user = env.get('SMTP_USER') or ''
        self.password = env.get('SMTP_PASSWORD') or ''
        self.security = (env.get('SMTP_SECURITY') or 'starttls').strip().lower()
        self.sender = (env.get('MAIL_FROM') or self.user).strip()
        self.outbox = (env.get('MAIL_OUTBOX') or '').strip()

    @property
    def enabled(self) -> bool:
        has_transport = bool(self.outbox) or bool(self.host and self.sender)
        return bool(self.public_url.startswith(('https://', 'http://')) and has_transport)


def settings() -> MailSettings:
    return MailSettings()


def build_message(cfg: MailSettings, to: str, subject: str, text: str) -> EmailMessage:
    msg = EmailMessage()
    msg['From'] = formataddr(('SHAD', cfg.sender or 'no-reply@localhost'))
    msg['To'] = to
    msg['Subject'] = subject
    msg['Message-ID'] = make_msgid(domain=(cfg.sender.split('@')[-1] if '@' in cfg.sender else 'localhost'))
    msg.set_content(text)
    return msg


def _deliver(cfg: MailSettings, msg: EmailMessage):
    if cfg.outbox:
        folder = Path(cfg.outbox)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f'{time.strftime("%Y%m%d-%H%M%S")}-{time.monotonic_ns()}.eml').write_bytes(bytes(msg))
        return
    context = ssl.create_default_context()
    if cfg.security == 'ssl':
        client = smtplib.SMTP_SSL(cfg.host, cfg.port, timeout=20, context=context)
    else:
        client = smtplib.SMTP(cfg.host, cfg.port, timeout=20)
    with client:
        if cfg.security == 'starttls':
            client.starttls(context=context)
        if cfg.user:
            client.login(cfg.user, cfg.password)
        client.send_message(msg)


async def send_mail(to: str, subject: str, text: str, cfg: MailSettings | None = None) -> bool:
    """Отправляет письмо; ошибку доставки пишет в журнал и возвращает False (пользователю не раскрывается)."""
    cfg = cfg or settings()
    if not cfg.enabled:
        return False
    try:
        await asyncio.to_thread(_deliver, cfg, build_message(cfg, to, subject, text))
        return True
    except Exception as exc:  # сеть, авторизация SMTP, отказ сервера
        log.warning('mail delivery failed: %s', type(exc).__name__)
        return False
