# Восстановление пароля по почте: настройки почты, запрос (без раскрытия учётных записей), смена по ссылке.
# Запуск: pytest tests/test_password_reset.py -q
import asyncio
import email
from pathlib import Path

import pytest
from core import ValidationError

from app.core import mailer
from app.core.auth_guard import login_guard
from app.scenarios.users import password_reset as pr
from app.scenarios.users.password_reset import (ConfirmPasswordReset, ConfirmResetDTO, RequestPasswordReset,
                                                RequestResetDTO, reset_letter, token_hash)


def run(coro):
    return asyncio.run(coro)


def test_mail_needs_site_address_and_transport():
    assert not mailer.MailSettings({}).enabled
    assert not mailer.MailSettings({'SMTP_HOST': 'smtp.example.ru', 'MAIL_FROM': 'a@example.ru'}).enabled
    assert mailer.MailSettings({'SHAD_PUBLIC_URL': 'https://myshad.example/', 'SMTP_HOST': 'smtp.example.ru',
                                'MAIL_FROM': 'a@example.ru'}).public_url == 'https://myshad.example'
    assert mailer.MailSettings({'SHAD_PUBLIC_URL': 'http://localhost:5174', 'MAIL_OUTBOX': 'x'}).enabled


def test_outbox_writes_letter(tmp_path):
    cfg = mailer.MailSettings({'SHAD_PUBLIC_URL': 'http://localhost:5174', 'MAIL_OUTBOX': str(tmp_path),
                               'MAIL_FROM': 'no-reply@shad.test'})
    assert run(mailer.send_mail('anna@example.test', 'Тема', 'Текст письма', cfg))
    msg = email.message_from_bytes(next(Path(tmp_path).glob('*.eml')).read_bytes())
    assert msg['To'] == 'anna@example.test' and 'Текст письма' in msg.get_payload(decode=True).decode()


def test_letter_greets_by_first_name():
    text = reset_letter('Кузнецов Илья Сергеевич', 'https://site/reset-password#token=abc')
    assert text.startswith('Здравствуйте, Илья!') and '#token=abc' in text and 'проигнорируйте' in text


class ResetDB:
    """Пользователь 7 (anna); пароль меняется только по живой неиспользованной ссылке."""

    def __init__(self, blocked=False, admin=False, recent=0, link=None):
        self.blocked, self.admin, self.recent, self.link = blocked, admin, recent, link
        self.inserted, self.users_updated, self.claims = [], [], 0

    async def query(self, sql, params=None, channel=None):
        if sql.startswith('SELECT u.id, u.email'):
            if params['login'] not in ('anna', 'Anna@Example.test'):
                return []
            return [{'id': 7, 'email': 'anna@example.test', 'full_name': 'Иванова Анна', 'is_admin': self.admin,
                     'blocked_at': '2026-01-01' if self.blocked else None}]
        if sql.startswith('SELECT count(*)'):
            return [{'n': self.recent}]
        if sql.startswith('INSERT INTO password_resets'):
            self.inserted.append(params)
            return []
        if sql.startswith('SELECT pr.id'):
            ok = self.link and params['hash'] == token_hash(self.link)
            return [{'id': 1, 'user_id': 7, 'username': 'anna', 'blocked_at': None}] if ok else []
        if sql.startswith('UPDATE password_resets SET used_at = now() WHERE id'):
            self.claims += 1
            return [{'id': 1}] if self.claims == 1 else []
        if sql.startswith('UPDATE "users"'):
            self.users_updated.append(params)
            return []
        return []


@pytest.fixture
def mail_on(monkeypatch, tmp_path):
    monkeypatch.setenv('SHAD_PUBLIC_URL', 'https://shad.test')
    monkeypatch.setenv('MAIL_OUTBOX', str(tmp_path))
    sent = []

    async def fake_send(to, subject, text, cfg=None):
        sent.append((to, text))
        return True

    monkeypatch.setattr(mailer, 'send_mail', fake_send)
    return sent


def request(db, login):
    async def go():
        result = await RequestPasswordReset(db=db).execute(RequestResetDTO(login=login, ip='1.2.3.4'))
        await asyncio.gather(*pr._pending)
        return result
    return asyncio.run(go())


def test_request_sends_link_with_token_in_fragment(mail_on):
    db = ResetDB()
    assert request(db, 'Anna@Example.test').ok
    (to, text), = mail_on
    token = text.split('#token=')[1].split()[0]
    assert to == 'anna@example.test' and 'https://shad.test/reset-password#token=' in text
    assert db.inserted[0]['hash'] == token_hash(token) and token not in str(db.inserted)


@pytest.mark.parametrize('db, login', [
    (ResetDB(), 'nobody'), (ResetDB(blocked=True), 'anna'), (ResetDB(admin=True), 'anna'), (ResetDB(recent=3), 'anna'),
])
def test_request_answers_the_same_without_letter(mail_on, db, login):
    assert request(db, login).ok and not mail_on and not db.inserted


def test_confirm_changes_password_once_and_ends_sessions():
    db = ResetDB(link='t' * 43)
    login_guard.user.fail('anna')
    assert run(ConfirmPasswordReset(db=db).execute(ConfirmResetDTO(token='t' * 43, new_password='Новый-пароль-1'))).ok
    assert db.users_updated[0]['uid'] == 7 and db.users_updated[0]['h'].startswith('$2')
    assert 'anna' not in login_guard.user.items
    with pytest.raises(ValidationError, match='недействительна'):
        run(ConfirmPasswordReset(db=db).execute(ConfirmResetDTO(token='t' * 43, new_password='Новый-пароль-2')))


def test_confirm_rejects_unknown_link():
    with pytest.raises(ValidationError, match='Запросите восстановление'):
        run(ConfirmPasswordReset(db=ResetDB(link='a' * 43)).execute(
            ConfirmResetDTO(token='b' * 43, new_password='Новый-пароль-1')))
