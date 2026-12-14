"""Защита входа и регистрации от перебора (память процесса: приложение работает одним процессом).

Вход. Неудачей считается неверная пара «логин — пароль» (заблокированная учётная запись — не перебор).
- адрес + логин: 5 неудач за 15 минут — пауза 15 минут (обычный подбор пароля к одной записи);
- адрес: 30 неудач за 15 минут — пауза 15 минут (перебор многих логинов с одного адреса);
- логин: 50 неудач за час со всех адресов — пауза 15 минут (распределённый подбор). Порог высокий,
  чтобы чужие попытки не могли надолго закрыть вход владельцу записи.
Успешный вход сбрасывает счётчик пары «адрес + логин».

Регистрация и запрос восстановления пароля считаются попытками независимо от результата.
"""
import math

from app.core.exceptions import TooManyRequestsError
from app.realtime.guard import FailureTracker


def _minutes(seconds: float) -> str:
    n = max(1, math.ceil(seconds / 60))
    word = 'минуту' if n % 10 == 1 and n % 100 != 11 else \
        'минуты' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'минут'
    return f'{n} {word}'


class LoginGuard:
    def __init__(self):
        self.pair = FailureTracker(5, 15 * 60, 15 * 60)
        self.ip = FailureTracker(30, 15 * 60, 15 * 60)
        self.user = FailureTracker(50, 60 * 60, 15 * 60)

    @staticmethod
    def _keys(ip: str, username: str):
        name = username.strip().lower()
        return f'{ip}\n{name}', ip, name

    def check(self, ip: str, username: str, now: float | None = None):
        pair, addr, name = self._keys(ip, username)
        wait = max(self.pair.retry_after(pair, now), self.ip.retry_after(addr, now), self.user.retry_after(name, now))
        if wait > 0:
            raise TooManyRequestsError(f'Слишком много неудачных попыток входа. Повторите через {_minutes(wait)}')

    def failed(self, ip: str, username: str, now: float | None = None):
        pair, addr, name = self._keys(ip, username)
        self.pair.fail(pair, now)
        self.ip.fail(addr, now)
        self.user.fail(name, now)

    def succeeded(self, ip: str, username: str):
        self.pair.reset(self._keys(ip, username)[0])


class AttemptLimit:
    """Не больше limit попыток за window секунд с одного адреса; затем пауза на то же окно."""

    def __init__(self, limit: int, window_seconds: float, message: str):
        self.tracker = FailureTracker(limit, window_seconds, window_seconds)
        self.message = message

    def hit(self, ip: str, now: float | None = None):
        wait = self.tracker.retry_after(ip, now)
        if wait > 0:
            raise TooManyRequestsError(f'{self.message}. Повторите через {_minutes(wait)}')
        self.tracker.fail(ip, now)


login_guard = LoginGuard()
register_limit = AttemptLimit(30, 60 * 60, 'Слишком много регистраций с вашего адреса')
recovery_limit = AttemptLimit(5, 15 * 60, 'Слишком много запросов восстановления пароля')
reset_confirm_limit = AttemptLimit(20, 15 * 60, 'Слишком много попыток сменить пароль по ссылке')
