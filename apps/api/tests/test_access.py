"""Asks every route of the API as each kind of person, so a new one cannot be forgotten."""

import uuid

import pytest

from archive_api.main import app

API = "/api/v1"
PUBLIC = {
    ("GET", f"{API}/auth/config"),
    ("POST", f"{API}/auth/register"),
    ("POST", f"{API}/auth/login"),
    ("GET", f"{API}/files/{{token}}"),  # the signature in the address is the permission
}
# What someone who can only read may still do: ask, and organise their own conversations.
VIEWER = {
    "/search", "/conversations", "/conversations/{conversation_id}",
    "/conversations/{conversation_id}/ask", "/answers/{answer_id}/again",
    "/answers/{answer_id}/stop", "/answers/{answer_id}/feedback",
    "/documents/{document_id}/summary", "/versions/{version_id}/link",
}  # fmt: skip


def _routes():
    for path, methods in app.openapi()["paths"].items():
        yield from ((method.upper(), path) for method in methods)


ROUTES = sorted(set(_routes()))
INSIDE = [(m, p) for m, p in ROUTES if p.startswith(f"{API}/workspaces/{{workspace_id}}")]


def _ask(client, method, path, workspace=None):
    address = path.replace("{workspace_id}", workspace or str(uuid.uuid4()))
    while "{" in address:
        start, end = address.index("{"), address.index("}")
        address = address[:start] + str(uuid.uuid4()) + address[end + 1 :]
    return client.request(method, address, json={} if method != "GET" else None)


def test_the_list_of_routes_is_complete():
    assert len(ROUTES) > 80 and len(INSIDE) > 70


def test_only_a_few_routes_answer_a_visitor(anonymous):
    for method, path in ROUTES:
        if (method, path) in PUBLIC or path == "/api/health":
            continue
        assert _ask(anonymous, method, path).status_code == 401, (method, path)


def test_every_workspace_route_hides_from_strangers(client, other):
    workspace = client.workspace().rsplit("/", 1)[1]
    for method, path in INSIDE:
        there = _ask(other, method, path, workspace)
        nowhere = _ask(other, method, path)
        assert there.status_code == nowhere.status_code == 404, (method, path)
        assert there.json() == nowhere.json(), (method, path)


def test_someone_who_can_read_cannot_write(client, other):
    address = client.workspace()
    client.invite(address, other, "viewer")
    workspace = address.rsplit("/", 1)[1]
    allowed = set()
    for method, path in INSIDE:
        if method == "GET":
            continue
        short = path.removeprefix(f"{API}/workspaces/{{workspace_id}}")
        if _ask(other, method, path, workspace).status_code != 403:
            allowed.add(short)
    assert allowed == VIEWER


@pytest.mark.parametrize("path", ["/api/health", f"{API}/auth/me", "/api/docs"])
def test_answers_carry_a_policy(anonymous, path):
    reply = anonymous.get(path)
    assert reply.headers["content-security-policy"].startswith("default-src 'none'")
    assert "http://" not in reply.text and "https://" not in reply.text
