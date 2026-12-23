import io
import socket

import httpcore
import pytest

from archive_api import fetch
from archive_api.models import Document


@pytest.mark.parametrize(
    "url",
    ["ftp://example.com", "file:///etc/passwd", "http://user:pw@example.com", "http://example.com:6379",
     "http://", "https://example.com:99999"],
)  # fmt: skip
def test_addresses_that_are_never_requested(url):
    with pytest.raises(fetch.FetchError):
        fetch.check(url)


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "172.17.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
     "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "2002:7f00:1::", "224.0.0.1"],
)  # fmt: skip
def test_private_addresses(monkeypatch, address):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (address, 80))])
    with pytest.raises(fetch.FetchError, match="public internet"):
        fetch.resolve("harmless.example", 80)


def test_one_private_answer_is_enough_to_refuse(monkeypatch):
    answers = [(0, 0, 0, "", (a, 80)) for a in ("93.184.215.14", "10.0.0.1")]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: answers)
    with pytest.raises(fetch.FetchError):
        fetch.resolve("mixed.example", 80)


def test_services_inside_the_network_cannot_be_reached():
    for host in ("redis", "postgres", "storage", "localhost"):
        with pytest.raises(fetch.FetchError):
            fetch.download(f"http://{host}/", io.BytesIO(), 1000)


class Site(httpcore.SyncBackend):
    """Plays back answers instead of opening connections, after the real address check."""

    answers: list[bytes] = []
    asked: list[str] = []

    def connect_tcp(self, host, port, *args, **kwargs):
        type(self).asked.append(host)
        fetch.resolve(host, port)
        return httpcore.MockStream([type(self).answers.pop(0)])


@pytest.fixture
def site(monkeypatch):
    real = socket.getaddrinfo

    def resolver(host, *a, **k):
        if not str(host).endswith(".example"):
            return real(host, *a, **k)  # Redis and the database also use this function
        return [(0, 0, 0, "", ("10.0.0.9" if host == "inside.example" else "93.184.215.14", 80))]

    monkeypatch.setattr(socket, "getaddrinfo", resolver)
    monkeypatch.setattr(fetch, "_PublicOnly", Site)
    Site.answers, Site.asked = [], []
    return Site


def answer(status: str, body: bytes = b"", **headers: str) -> bytes:
    lines = [f"HTTP/1.1 {status}", f"content-length: {len(body)}", "connection: close"]
    lines += [f"{name}: {value}" for name, value in headers.items()]
    return "\r\n".join(lines).encode() + b"\r\n\r\n" + body


def test_redirects_are_followed_and_checked(site):
    site.answers = [answer("302 Found", location="/final"), answer("200 OK", b"<p>Hi</p>")]
    body = io.BytesIO()
    assert fetch.download("http://site.example/start", body, 1000)[0] == "http://site.example/final"
    assert body.getvalue() == b"<p>Hi</p>"
    site.answers = [answer("302 Found", location="http://inside.example/")]
    with pytest.raises(fetch.FetchError, match="public internet"):
        fetch.download("http://site.example/", io.BytesIO(), 1000)


def test_size_status_and_loops(site):
    site.answers = [answer("200 OK", b"x" * 5000)]
    with pytest.raises(fetch.FetchError, match="larger"):
        fetch.download("http://site.example/", io.BytesIO(), 1000)
    site.answers = [answer("404 Not Found")]
    with pytest.raises(fetch.FetchError, match="404"):
        fetch.download("http://site.example/", io.BytesIO(), 1000)
    site.answers = [answer("302 Found", location="/again")] * 9
    with pytest.raises(fetch.FetchError, match="too many"):
        fetch.download("http://site.example/", io.BytesIO(), 1000)


def test_a_web_page_becomes_a_document(client, work, site, db):
    space = client.workspace()
    page = (b"<html><head><title>Fog</title></head><body><nav>Menu</nav><main><h1>Fog</h1>"
            b"<p>Fog closes the harbour for nine days each year.</p></main></body></html>")  # fmt: skip
    site.answers = [answer("200 OK", page, **{"content-type": "text/html; charset=utf-8"})]
    reply = client.post(f"{space}/documents/web", json={"url": "http://site.example/fog"})
    assert reply.status_code == 201
    work()
    found = client.get(f"{space}/documents/{reply.json()['id']}").json()
    assert (found["title"], found["versions"][0]["status"]) == ("Fog", "completed")
    again = client.post(f"{space}/documents/web", json={"url": "http://site.example/fog"})
    assert again.status_code == 409
    client.post(f"{space}/documents/web", json={"url": "http://inside.example/"})
    work()
    failed = db.query(Document).filter_by(url="http://inside.example/").one()
    version = client.get(f"{space}/documents/{failed.id}").json()["versions"][0]
    assert "public internet" in version["error"]
    assert (
        client.post(f"{space}/documents/web", json={"url": "file:///etc/passwd"}).status_code == 422
    )
