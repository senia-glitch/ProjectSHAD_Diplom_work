# Защита входа и регистрации от перебора.
# Запуск: pytest tests/test_auth_guard.py -q
import pytest

from app.core.auth_guard import AttemptLimit, LoginGuard
from app.core.exceptions import TooManyRequestsError


def test_five_wrong_passwords_pause_this_address_and_login():
    g = LoginGuard()
    for i in range(5):
        g.check('1.1.1.1', 'Anna', now=i)
        g.failed('1.1.1.1', 'Anna', now=i)
    with pytest.raises(TooManyRequestsError, match='Повторите через 15 минут'):
        g.check('1.1.1.1', ' anna ', now=10)
    g.check('2.2.2.2', 'anna', now=10)      # хозяйка записи с другого адреса входит
    g.check('1.1.1.1', 'boris', now=10)     # другие логины с этого адреса — тоже
    g.check('1.1.1.1', 'anna', now=5 + 15 * 60)  # пауза прошла


def test_success_resets_pair_counter():
    g = LoginGuard()
    for i in range(4):
        g.failed('1.1.1.1', 'anna', now=i)
    g.succeeded('1.1.1.1', 'anna')
    g.failed('1.1.1.1', 'anna', now=5)
    g.check('1.1.1.1', 'anna', now=6)


def test_one_address_guessing_many_logins_is_paused():
    g = LoginGuard()
    for i in range(30):
        g.failed('1.1.1.1', f'user{i}', now=i)
    with pytest.raises(TooManyRequestsError):
        g.check('1.1.1.1', 'someone-new', now=40)


def test_distributed_guessing_of_one_login_is_paused():
    g = LoginGuard()
    for i in range(50):
        g.failed(f'10.0.0.{i}', 'anna', now=i)
    with pytest.raises(TooManyRequestsError):
        g.check('10.9.9.9', 'anna', now=60)


def test_attempt_limit_counts_every_attempt():
    limit = AttemptLimit(3, 3600, 'Слишком много регистраций с вашего адреса')
    for i in range(3):
        limit.hit('1.1.1.1', now=i)
    with pytest.raises(TooManyRequestsError, match='регистраций.*60 минут'):
        limit.hit('1.1.1.1', now=10)
    limit.hit('2.2.2.2', now=10)
