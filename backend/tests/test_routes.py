import pytest

from backend.app import create_app
from backend.app.config import BaseConfig, TestingConfig


def test_index_renders_frontend_template():
    client = create_app(TestingConfig).test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"Drinking water in Switzerland" in response.data


def test_static_assets_served():
    client = create_app(TestingConfig).test_client()

    assert client.get("/static/css/style.css").status_code == 200


def test_amenities_rejects_malformed_bbox():
    client = create_app(TestingConfig).test_client()

    response = client.get("/api/amenities?bbox=bad,input,here,oops")

    assert response.status_code == 400
    assert "error" in response.json


def test_create_app_fails_without_secret_key():
    class _MissingSecret(BaseConfig):
        SECRET_KEY = None

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(_MissingSecret)
