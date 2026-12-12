import json

import pytest


@pytest.fixture
def configure_test_operator():
    """Provide an operator for integration scenarios that register synthetic users."""
    from sqlalchemy import create_engine, text

    engines = []

    def configure(url):
        engine = create_engine(url, hide_parameters=True)
        assert 'test' in engine.url.database.lower()
        settings = json.dumps({'operator': {'name': 'Тестовый оператор', 'email': 'privacy@example.test'},
                               'version': 1, 'edition_date': '2026-12-11'})
        with engine.begin() as db:
            previous = db.execute(text("SELECT value, updated_at, updated_by FROM platform_settings "
                                       "WHERE key = 'privacy_policy'")).mappings().first()
            db.execute(text("INSERT INTO platform_settings(key, value, updated_at) "
                            "VALUES ('privacy_policy', :value, now()) "
                            "ON CONFLICT(key) DO UPDATE SET value = EXCLUDED.value"), {'value': settings})
        engines.append((engine, previous))

    yield configure

    for engine, previous in engines:
        try:
            with engine.begin() as db:
                if previous is None:
                    db.execute(text("DELETE FROM platform_settings WHERE key = 'privacy_policy'"))
                else:
                    db.execute(text("UPDATE platform_settings SET value = :value, updated_at = :updated_at, "
                                    "updated_by = :updated_by WHERE key = 'privacy_policy'"), previous)
        finally:
            engine.dispose()
