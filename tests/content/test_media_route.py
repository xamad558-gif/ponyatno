"""``/media/{asset_id}``: a published picture from the server's folder, nothing else."""

from __future__ import annotations

import os
import subprocess

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from _safety import safe_test_dsn
from server.content.media import media
from server.core.db import get_session
from server.core.errors import install_error_handlers

DSN = safe_test_dsn()


@pytest.fixture(scope="module")
def engine():
    subprocess.run(["alembic", "upgrade", "head"], check=True, capture_output=True,
                   env={**os.environ, "DATABASE_URL": DSN})
    eng = create_engine(DSN, future=True)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine):
    with engine.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


@pytest.fixture
def client(db):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(media)

    def provide():
        with Session(bind=db, join_transaction_mode="create_savepoint") as s:
            yield s

    app.dependency_overrides[get_session] = provide
    return TestClient(app, raise_server_exceptions=False)


def picture(db, key: str, status: str = "published") -> str:
    row = db.execute(text(
        "INSERT INTO media_asset (storage_key, mime, width, height, source, license, status) "
        "VALUES (:k, 'image/jpeg', 10, 10, 'ai_generated', 'test', :s) RETURNING id"
    ), {"k": key, "s": status}).scalar_one()
    return f"img_{row}"


def test_a_published_picture_is_served_with_its_type(client, db):
    response = client.get(f"/media/{picture(db, 'unit1/l1_kot.jpg')}")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content[:2] == b"\xff\xd8"
    assert "max-age" in response.headers["cache-control"]


def test_a_draft_picture_is_not_served(client, db):
    assert client.get(f"/media/{picture(db, 'unit1/l1_mama.jpg', 'draft')}").status_code == 404


@pytest.mark.parametrize("key", ["../media.py", "../../core/settings.py", "unit1/missing.jpg"])
def test_nothing_outside_the_folder_or_missing_is_served(client, db, key):
    assert client.get(f"/media/{picture(db, key)}").status_code == 404


@pytest.mark.parametrize("asset_id", [
    "img_999999999", "aud_123", "img_x", "1", "img_", "img_0", "img_-1", "img_+1", "img_1 ", "img_１",
    "img_²", "img_٣",                      # superscript two, Arabic-Indic three: isdigit() says yes
    f"img_{2**63 - 1}", f"img_{2**63}", "img_" + "9" * 40,   # BIGINT edge, just above it, far above it
])
def test_an_unknown_or_malformed_id_is_404(client, asset_id):
    assert client.get(f"/media/{asset_id}").status_code == 404


# --- recordings ----------------------------------------------------------------------

def recording(db, key: str) -> str:
    from server.core.storage import audio_asset_id
    db.execute(text(
        "INSERT INTO sentence (group_id, lang, text, status, audio_key) "
        "VALUES (nextval('sentence_group_seq'), 'ru', :t, 'published', :k)"
    ), {"t": f"Тест {key}.", "k": key})
    return audio_asset_id(key)


@pytest.fixture
def folder(tmp_path, monkeypatch):
    import server.content.media as module
    monkeypatch.setattr(module, "MEDIA_ROOT", tmp_path)
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "s_test.mp3").write_bytes(b"ID3\x04fake mp3")
    (tmp_path / "audio" / "stray.mp3").write_bytes(b"ID3\x04not in any lesson")
    return tmp_path


def test_a_recording_a_sentence_uses_is_served_as_audio(client, db, folder):
    response = client.get(f"/media/{recording(db, 'audio/s_test.mp3')}")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.content.startswith(b"ID3")


def test_a_recording_no_lesson_uses_is_not_served(client, folder):
    from server.core.storage import audio_asset_id
    assert client.get(f"/media/{audio_asset_id('audio/stray.mp3')}").status_code == 404


@pytest.mark.parametrize("key", ["audio/missing.mp3", "../media.py", "audio/../../secret.mp3"])
def test_a_missing_or_outside_recording_is_404(client, db, folder, key):
    assert client.get(f"/media/{recording(db, key)}").status_code == 404


@pytest.mark.parametrize("asset_id", ["aud_", "aud_xyz", "aud_0123456789abcdeg", "aud_0123456789ABCDEF"])
def test_a_malformed_recording_id_is_404(client, asset_id):
    assert client.get(f"/media/{asset_id}").status_code == 404
