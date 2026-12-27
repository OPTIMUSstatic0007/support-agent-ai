from fastapi.testclient import TestClient

from app.main import create_app


def test_unexpected_error_returns_a_clean_500():
    app = create_app()

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret detail")

    response = TestClient(app, raise_server_exceptions=False).get("/boom")

    assert response.status_code == 500
    assert response.json()["error"]["message"] == "Internal server error"
    assert "secret detail" not in response.text
