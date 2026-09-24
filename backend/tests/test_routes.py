from backend.server import create_app


def test_health_endpoint():
    app = create_app({"TESTING": True})
    client = app.test_client()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_index_uses_frontend_template_and_static_assets():
    app = create_app({"TESTING": True})
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"Drinking water in Switzerland" in response.data
    assert client.get("/static/css/style.css").status_code == 200


def test_stats_rejects_unknown_group():
    app = create_app({"TESTING": True})
    client = app.test_client()

    response = client.get("/api/stats?group_by=country")

    assert response.status_code == 400
