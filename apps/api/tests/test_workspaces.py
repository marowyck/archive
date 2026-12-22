import io
from datetime import timedelta

import pytest
from conftest import API

from archive_api import storage
from archive_api.models import Invitation, Membership, User, Workspace, now


def test_create_list_update_delete(client):
    url = client.workspace("University")
    body = {"description": "Courses", "color": "mint", "mark": "strata"}
    assert client.patch(url, json=body).json() | body == client.get(url).json()
    assert [w["name"] for w in client.get(f"{API}/workspaces").json()] == ["University"]
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("body", [{"name": "  "}, {"name": "x", "color": "red"}, {}])
def test_bad_workspaces_are_refused(client, body):
    assert client.post(f"{API}/workspaces", json=body).status_code == 422


def test_strangers_cannot_tell_that_a_workspace_exists(client, other):
    url = client.workspace()
    missing = f"{API}/workspaces/00000000-0000-0000-0000-000000000000"
    for path in ("", "/members", "/invitations"):
        reply = other.get(url + path)
        assert (reply.status_code, reply.json()) == (404, other.get(missing + path).json())
    assert other.patch(url, json={"name": "Mine"}).status_code == 404
    assert other.delete(url).status_code == 404
    assert other.get(f"{API}/workspaces").json() == []


def test_roles(client, other):
    url = client.workspace()
    client.invite(url, other, "editor")
    assert other.get(url).json()["role"] == "editor"
    assert other.patch(url, json={"name": "Mine"}).status_code == 403
    assert other.delete(url).status_code == 403
    assert other.post(f"{url}/invitations", json={}).status_code == 403
    mine, theirs = client.user["id"], other.user["id"]
    assert other.delete(f"{url}/members/{mine}").status_code == 403
    assert client.patch(f"{url}/members/{theirs}", json={"role": "owner"}).status_code == 204
    assert other.patch(url, json={"name": "Ours"}).json()["name"] == "Ours"


def test_a_workspace_always_keeps_an_owner(client, other):
    url = client.workspace()
    me = f"{url}/members/{client.user['id']}"
    assert client.delete(me).status_code == 409
    assert client.patch(me, json={"role": "viewer"}).status_code == 409
    client.invite(url, other, "viewer")
    client.patch(f"{url}/members/{other.user['id']}", json={"role": "owner"})
    assert client.delete(me).status_code == 204
    assert client.get(url).status_code == 404


def test_invitations_work_once(client, other, anonymous, db):
    url = client.workspace()
    link = client.post(f"{url}/invitations", json={"role": "viewer"}).json()["url"]
    token = link.split("#")[1]
    assert token not in db.query(Invitation).one().token_hash
    assert other.post(f"{API}/invitations/{token}/accept").json()["role"] == "viewer"
    late = anonymous.sign_up("late@example.com")
    assert late.post(f"{API}/invitations/{token}/accept").status_code == 404
    assert client.get(f"{url}/invitations").json() == []


def test_expired_and_revoked_invitations(client, other, db):
    url = client.workspace()
    created = client.post(f"{url}/invitations", json={}).json()
    token = created["url"].split("#")[1]
    invitation = db.query(Invitation).one()
    invitation.expires_at = now() - timedelta(minutes=1)
    db.commit()
    assert other.post(f"{API}/invitations/{token}/accept").status_code == 404
    assert client.delete(f"{url}/invitations/{created['id']}").status_code == 204
    assert client.delete(f"{url}/invitations/{created['id']}").status_code == 404


def test_deleting_an_account_removes_only_workspaces_left_without_an_owner(client, other, db):
    client.workspace("Alone")
    shared = client.workspace("Shared")
    client.invite(shared, other, "viewer")
    client.patch(f"{shared}/members/{other.user['id']}", json={"role": "owner"})
    wrong = client.post(f"{API}/auth/delete-account", json={"email": "x@example.com"})
    assert wrong.status_code == 400
    gone = client.post(f"{API}/auth/delete-account", json={"email": "ana@example.com"})
    assert gone.status_code == 204
    assert [w.name for w in db.query(Workspace)] == ["Shared"]
    assert db.query(Membership).count() == db.query(User).count() == 1


def test_storage_round_trip_and_workspace_cleanup(client):
    url = client.workspace()
    key = f"{url.rsplit('/', 1)[1]}/originals/abc"
    storage.put(key, io.BytesIO(b"hello"), "text/plain")
    size, chunks = storage.stream(key)
    assert (size, b"".join(chunks)) == (5, b"hello")
    client.delete(url)
    assert not storage.exists(key)
