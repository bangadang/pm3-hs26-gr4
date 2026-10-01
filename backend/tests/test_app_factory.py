import pytest

from backend.app import create_app
from backend.app.config import BaseConfig


def test_create_app_fails_without_secret_key():
    class _MissingSecret(BaseConfig):
        SECRET_KEY = None

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(_MissingSecret)


def test_create_app_fails_with_empty_secret_key():
    class _EmptySecret(BaseConfig):
        SECRET_KEY = ""

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(_EmptySecret)
