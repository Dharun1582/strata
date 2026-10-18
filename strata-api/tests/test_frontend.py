from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.frontend import IMMUTABLE, mount_frontend


def _client(tmp_path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("APP")
    (tmp_path / "view.html").write_text("VIEWER")
    (tmp_path / "assets" / "app-abc.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    app = FastAPI()

    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    mount_frontend(app, str(tmp_path))
    return TestClient(app)


def test_pages_and_viewer(tmp_path):
    c = _client(tmp_path)
    assert c.get("/").text == "APP"
    assert c.get("/albums/123").text == "APP"  # client-side route
    assert c.get("/@dharun/goa-trip").text == "VIEWER"
    assert c.get("/@dharun/goa-trip/").text == "VIEWER"
    assert c.get("/").headers["cache-control"] == "no-cache"


def test_assets_are_cached_forever(tmp_path):
    c = _client(tmp_path)
    r = c.get("/assets/app-abc.js")
    assert r.status_code == 200 and r.headers["cache-control"] == IMMUTABLE
    assert c.get("/favicon.svg").text == "<svg/>"


def test_api_paths_are_not_swallowed(tmp_path):
    c = _client(tmp_path)
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/nope").status_code == 404


def test_no_path_traversal(tmp_path):
    (tmp_path.parent / "secret.txt").write_text("nope")
    c = _client(tmp_path)
    assert c.get("/../secret.txt").text != "nope"
    assert c.get("/%2e%2e/secret.txt").text != "nope"
