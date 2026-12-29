"""Production must not start with placeholder secrets."""

import pytest

import config
from app import create_app


@pytest.mark.parametrize("secret", [None, *sorted(config.INSECURE_SECRET_KEYS)])
def test_production_rejects_missing_or_placeholder_secret_key(secret):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", config_override={"SECRET_KEY": secret})


def test_production_starts_with_real_secret_key():
    app = create_app("production", config_override={"SECRET_KEY": "a-real-random-key"})
    assert app.config["SECRET_KEY"] == "a-real-random-key"


def _db_config(**extra):
    return {"DB_HOST": "h", "DB_PORT": 3306, "DB_USER": "u", "DB_PASSWORD": "p", "DB_NAME": "n", **extra}


def test_database_ssl_options():
    import ssl

    import pytest

    from app.db import _connect_kwargs

    assert "ssl" not in _connect_kwargs(_db_config())
    context = _connect_kwargs(_db_config(DB_SSL=True))["ssl"]
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert _connect_kwargs(_db_config(DB_SSL_CA="/ca.pem"))["ssl"] == {"ca": "/ca.pem"}
    with pytest.raises(ssl.SSLError):
        _connect_kwargs(_db_config(DB_SSL_CA="-----BEGIN CERTIFICATE-----\nbad\n-----END CERTIFICATE-----"))
