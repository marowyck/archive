import pytest
from starlette.requests import Request

from archive_api import crypto
from archive_api.deps import client_address
from archive_api.models import LoginSession, User
from archive_api.settings import get_settings

LOGIN = {"email": "ana@example.com", "password": "correct horse battery"}


def test_register_login_logout(anonymous, db):
    client = anonymous.sign_up()
    assert client.get("/api/v1/auth/me").json()["email"] == "ana@example.com"
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    reply = client.post("/api/v1/auth/login", json=LOGIN | {"email": "ANA@Example.com"})
    assert reply.status_code == 200
    cookie = reply.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    raw = client.cookies["archive_session"]
    stored = db.query(LoginSession).one()
    assert raw not in (stored.token_hash, stored.csrf_token)
    assert db.query(User).one().password_hash.startswith("$argon2id$")


@pytest.mark.parametrize(
    "change", [{"password": "wrong password"}, {"email": "nobody@example.com"}]
)
def test_failed_login_says_the_same_thing(client, change):
    reply = client.post("/api/v1/auth/login", json=LOGIN | change)
    assert (reply.status_code, reply.json()["detail"]) == (401, "Email or password is incorrect.")


def test_login_is_rate_limited_per_account(anonymous):
    codes = [anonymous.post("/api/v1/auth/login", json=LOGIN).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[-1] == 429


def test_spoofed_forwarded_address_does_not_reset_the_limit(anonymous):
    body = {"name": "A", "email": "not-an-email", "password": "x"}
    codes = [
        anonymous.post(
            "/api/v1/auth/register", json=body, headers={"x-forwarded-for": f"9.9.9.{i}, 1.2.3.4"}
        ).status_code
        for i in range(12)
    ]
    assert codes[-1] == 429


def test_duplicate_and_weak_registration(client, anonymous):
    body = {"name": "B", "email": "ana@example.com", "password": "another password"}
    assert anonymous.post("/api/v1/auth/register", json=body).status_code == 409
    assert (
        anonymous.post("/api/v1/auth/register", json=body | {"password": "short"}).status_code
        == 422
    )


def test_writes_need_the_csrf_token(client):
    client.headers["x-csrf-token"] = "wrong"
    assert client.patch("/api/v1/auth/me", json={"name": "X"}).status_code == 403
    assert client.get("/api/v1/auth/me").status_code == 200


def test_password_change_signs_out_other_devices(client, anonymous):
    login = anonymous.post("/api/v1/auth/login", json=LOGIN)
    assert login.status_code == 200
    body = {"current": "wrong", "new": "a brand new password"}
    assert client.post("/api/v1/auth/password", json=body).status_code == 400
    body["current"] = LOGIN["password"]
    assert client.post("/api/v1/auth/password", json=body).status_code == 204
    assert anonymous.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 200


def test_encryption_round_trip():
    sealed = crypto.encrypt("secret")
    assert "secret" not in sealed
    assert crypto.decrypt(sealed) == "secret"
    assert crypto.decrypt("garbage") is None


def test_invented_addresses_do_not_escape_the_limits():
    def seen(forwarded: str | None) -> str:
        headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
        return client_address(
            Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})
        )

    assert seen("6.6.6.6, 7.7.7.7, 203.0.113.9") == "203.0.113.9"
    assert seen(None) == "10.0.0.1"


def test_address_behind_a_reverse_proxy(monkeypatch):
    monkeypatch.setattr(get_settings(), "proxies_in_front", 1)
    headers = [(b"x-forwarded-for", b"6.6.6.6, 203.0.113.9, 10.0.0.2")]
    request = Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})
    assert client_address(request) == "203.0.113.9"
