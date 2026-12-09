"""E-mail confirmation on sign-up (REQUIRE_EMAIL_VERIFICATION)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from sqlalchemy import text

from server.learner import api as learner_api
from server.learner.services import mail
from test_auth_api import PASSWORD, SECRET, bearer, db, engine, make_client, student  # noqa: F401


@pytest.fixture
def sent(monkeypatch):
    letters: list[dict] = []
    monkeypatch.setattr(mail, "send_confirmation", lambda settings, **kw: letters.append(kw) or True)
    learner_api._last_sent.clear()
    return letters


@pytest.fixture
def client(db, sent):
    return make_client(db, require_email_verification=True, public_url="https://ponyatno.example")


def token_of(letter: dict) -> str:
    url = urlparse(letter["link"])
    assert url.scheme == "https" and url.netloc == "ponyatno.example" and url.path == "/verify-email"
    return parse_qs(url.query)["token"][0]


def test_sign_up_sends_a_letter_and_gives_no_token(client, sent, db):
    r = client.post("/api/v1/auth/register", json=student())
    assert r.status_code == 201
    assert r.json() == {"status": "verification_sent", "email": "amal@example.org"}
    assert len(sent) == 1 and sent[0]["email"] == "amal@example.org" and sent[0]["lang"] == "ar"
    verified = db.execute(text("SELECT email_verified_at FROM user_account WHERE email = 'amal@example.org'")).scalar_one()
    assert verified is None


def test_login_waits_for_the_link_then_works(client, sent):
    client.post("/api/v1/auth/register", json=student())
    login = {"email": "amal@example.org", "password": PASSWORD}
    r = client.post("/api/v1/auth/login", json=login)
    assert r.status_code == 403 and r.json()["error"]["code"] == "email_not_verified"

    r = client.post("/api/v1/auth/verify-email", json={"token": token_of(sent[0])})
    assert r.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(r.json()["access_token"])).status_code == 200
    # Opening the link a second time is harmless.
    assert client.post("/api/v1/auth/verify-email", json={"token": token_of(sent[0])}).status_code == 200
    assert client.post("/api/v1/auth/login", json=login).status_code == 200


def test_wrong_password_still_says_invalid_credentials(client, sent):
    client.post("/api/v1/auth/register", json=student())
    r = client.post("/api/v1/auth/login", json={"email": "amal@example.org", "password": "wrong-password"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_expired_forged_and_foreign_links_are_refused(client, sent):
    client.post("/api/v1/auth/register", json=student())
    claims = jwt.decode(token_of(sent[0]), SECRET, algorithms=["HS256"])
    expired = jwt.encode({**claims, "exp": datetime.now(UTC) - timedelta(minutes=1)}, SECRET, "HS256")
    forged = jwt.encode(claims, "x" * 40, "HS256")
    login_token = jwt.encode({**claims, "purpose": None}, SECRET, "HS256")
    other_mail = jwt.encode({**claims, "email": "someone@else.org"}, SECRET, "HS256")
    r = client.post("/api/v1/auth/verify-email", json={"token": expired})
    assert r.status_code == 400 and r.json()["error"]["code"] == "link_expired"
    for bad in (forged, login_token, other_mail, "not-a-token-at-all"):
        r = client.post("/api/v1/auth/verify-email", json={"token": bad})
        assert r.status_code == 400 and r.json()["error"]["code"] == "link_invalid"


def test_resend_answers_the_same_and_pauses(client, sent):
    client.post("/api/v1/auth/register", json=student())
    learner_api._last_sent.clear()
    for email in ("amal@example.org", "nobody@example.org"):
        r = client.post("/api/v1/auth/resend-verification", json={"email": email})
        assert r.status_code == 202 and r.json() == {"status": "accepted"}
    assert len(sent) == 2  # sign-up + one resend; the unknown address gets nothing
    client.post("/api/v1/auth/resend-verification", json={"email": "amal@example.org"})
    assert len(sent) == 2  # within the pause: no second letter


def test_confirmed_accounts_get_no_letter(client, sent):
    client.post("/api/v1/auth/register", json=student())
    client.post("/api/v1/auth/verify-email", json={"token": token_of(sent[0])})
    learner_api._last_sent.clear()
    client.post("/api/v1/auth/resend-verification", json={"email": "amal@example.org"})
    assert len(sent) == 1


def test_switched_off_keeps_the_old_behaviour(db, sent):
    plain = make_client(db)
    r = plain.post("/api/v1/auth/register", json=student())
    assert r.status_code == 201 and "access_token" in r.json()
    assert sent == []
    verified = db.execute(text("SELECT email_verified_at FROM user_account WHERE email = 'amal@example.org'")).scalar_one()
    assert verified is not None


def test_letter_is_in_the_students_language():
    subject, body, plain = mail.compose("Moussa", "https://x/verify-email?token=t", "fr", 24)
    assert "confirmez" in subject and "Bonjour Moussa" in plain and "24 heures" in plain
    assert 'href="https://x/verify-email?token=t"' in body
    subject, body, _ = mail.compose("أمل", "https://x/v", "ar", 24)
    assert 'dir="rtl"' in body and "تأكيد" in subject
