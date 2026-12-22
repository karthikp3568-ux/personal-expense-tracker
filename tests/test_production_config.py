"""Production must not start with placeholder secrets or an open demo login."""

import importlib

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


@pytest.mark.parametrize("value, expected", [(None, False), ("false", False), ("true", True)])
def test_production_demo_login_is_opt_in(monkeypatch, value, expected):
    with monkeypatch.context() as patch:
        # Stop a developer's local .env from influencing the reloaded config
        patch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
        if value is None:
            patch.delenv("DEMO_LOGIN_ENABLED", raising=False)
        else:
            patch.setenv("DEMO_LOGIN_ENABLED", value)
        importlib.reload(config)
        assert config.ProductionConfig.DEMO_LOGIN_ENABLED is expected
    importlib.reload(config)
