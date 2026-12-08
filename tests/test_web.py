"""The API serves the built client (server/web.py) without shadowing itself."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.core.errors import install_error_handlers
from server.web import install_web


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>app</html>", encoding="utf-8")
    (tmp_path / "assets" / "app-123.js").write_text("js", encoding="utf-8")
    (tmp_path / "sw.js").write_text("sw", encoding="utf-8")
    (tmp_path.parent / "secret.txt").write_text("no", encoding="utf-8")
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/api/v1/thing")
    def thing() -> dict[str, str]:
        return {"ok": "yes"}

    install_web(app, str(tmp_path))
    return TestClient(app)


def test_api_routes_come_first(client):
    assert client.get("/api/v1/thing").json() == {"ok": "yes"}


def test_client_routes_load_the_app(client):
    for path in ("/", "/login", "/learn/lesson/27", "/admin/lessons"):
        r = client.get(path)
        assert r.status_code == 200 and r.text == "<html>app</html>", path
        assert r.headers["cache-control"] == "no-cache"


def test_files_are_served_with_the_right_cache(client):
    r = client.get("/assets/app-123.js")
    assert r.text == "js" and "immutable" in r.headers["cache-control"]
    r = client.get("/sw.js")
    assert r.text == "sw" and r.headers["cache-control"] == "no-cache"


def test_unknown_api_and_media_paths_stay_404(client):
    for path in ("/api/nope", "/api/v1/other", "/media/x.png", "/health"):
        assert client.get(path).status_code == 404, path


def test_no_file_outside_dist(client):
    r = client.get("/..%2Fsecret.txt")
    assert "no" != r.text


def test_nothing_without_a_dist():
    app = FastAPI()
    install_web(app, None)
    assert TestClient(app).get("/").status_code == 404


def test_a_dist_without_index_is_refused(tmp_path):
    with pytest.raises(RuntimeError):
        install_web(FastAPI(), str(tmp_path))
