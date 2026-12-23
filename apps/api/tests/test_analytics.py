from __future__ import annotations

from datetime import timedelta

import pytest
from conftest import Client, FakeModel
from sqlalchemy import select, update

from archive_api.main import app
from archive_api.models import Answer, Search, now

pytestmark = pytest.mark.usefixtures("read_each_file_once")
TEXT = "The battery bank has a voltage of 48 volts and feeds the drive motors of the lamp.\n"


@pytest.fixture
def space(client, work):
    space = client.workspace()
    client.post(f"{space}/notes", json={"title": "Power", "content": TEXT})
    work()
    return space


def search(client, space, query, **body):
    return client.post(f"{space}/search", json={"query": query, **body}).json()


def ask(client, space, monkeypatch, *replies):
    fake = FakeModel()
    fake.replies = list(replies)
    monkeypatch.setattr("archive_api.services.answers.get_model", lambda: fake)
    monkeypatch.setattr("archive_api.routers.conversations.get_model", lambda: fake)
    chat = client.post(f"{space}/conversations", json={}).json()["id"]
    question = {"question": "What is the voltage of the batteries?"}
    reply = client.post(f"{space}/conversations/{chat}/ask", json=question)
    assert reply.status_code == 200, reply.text


REPLY = {
    "statements": [
        {"citations": [{"source": 1, "quote": "a voltage of 48 volts"}], "text": "It is 48 volts."}
    ],
    "answers_the_question": True,
}


def test_an_empty_workspace_has_no_times(client):
    found = client.get(f"{client.workspace()}/analytics").json()
    assert found["contents"]["documents"] == 0 and len(found["daily"]) == 30
    assert found["processing"] == [] and found["searches"]["stages"] == []
    assert found["answers"]["models"] == [] and found["graph"]["usual_ms"] is None


def test_what_happened_is_counted(client, space, monkeypatch):
    search(client, space, "voltage")
    search(client, space, "albatross", mode="keyword")
    ask(client, space, monkeypatch, REPLY)
    found = client.get(f"{space}/analytics?days=7").json()
    assert found["contents"]["documents"] == 1 and found["contents"]["passages"] == 1
    assert found["contents"]["bytes"] > 0
    today = found["daily"][-1]
    assert len(found["daily"]) == 7
    assert (today["documents"], today["searches"], today["answers"]) == (1, 2, 1)
    names = [step["name"] for step in found["processing"]]
    assert (
        "chunk" in names and "embed" in names and all(s["failed"] == 0 for s in found["processing"])
    )
    assert found["searches"]["total"] == 3 and found["searches"]["empty"] == 1
    assert found["searches"]["stages"][-1]["name"] == "total"
    assert found["answers"]["by_status"] == {"answered": 1}
    [model] = found["answers"]["models"]
    assert model["answers"] == 1


def test_old_days_are_left_out(client, space, db):
    search(client, space, "voltage")
    db.execute(update(Search).values(created_at=now() - timedelta(days=20)))
    db.commit()
    assert client.get(f"{space}/analytics?days=7").json()["searches"]["total"] == 0
    assert client.get(f"{space}/analytics?days=30").json()["searches"]["total"] == 1
    assert client.get(f"{space}/analytics?days=5000").status_code == 422


def test_a_failed_document_is_listed_until_it_works(client, space, work, monkeypatch):
    broken = client.post(
        f"{space}/documents/upload", files={"file": ("broken.pdf", b"%PDF-1.4 nothing here")}
    )
    assert broken.status_code == 201, broken.text
    work()
    [failure] = client.get(f"{space}/analytics").json()["failures"]
    assert failure["title"] == "broken" and failure["error"]


def test_a_search_explains_itself(client, space, work):
    done = search(client, space, "voltage of the batteries")
    found = client.get(f"{space}/searches/{done['id']}").json()
    [passage] = found["passages"]
    assert passage["title"] == "Power" and passage["semantic"][0] == 1 and passage["current"]
    assert found["models"]["embedding"] == "multilingual-e5-small" and found["answer"] is None

    [document] = client.get(f"{space}/documents").json()["items"]
    client.put(f"{space}/notes/{document['id']}", json={"title": "Power", "content": "Other."})
    work()
    [passage] = client.get(f"{space}/searches/{done['id']}").json()["passages"]
    assert passage["current"] is False and "48 volts" in passage["quote"]
    client.delete(f"{space}/documents/{document['id']}")
    [passage] = client.get(f"{space}/searches/{done['id']}").json()["passages"]
    assert passage["title"] is None and passage["quote"] == ""


def test_problems_are_found(client, space, monkeypatch, db):
    search(client, space, "voltage")
    search(client, space, "albatross", mode="keyword")
    ask(client, space, monkeypatch, REPLY)
    assert len(client.get(f"{space}/searches").json()) == 3
    [problem] = client.get(f"{space}/searches?problems=true").json()
    assert problem["query"] == "albatross" and problem["results"] == 0
    db.scalars(select(Answer)).one().feedback = -1
    db.commit()
    problems = client.get(f"{space}/searches?problems=true").json()
    assert {p["answer"] for p in problems} == {None, "answered"}
    found = client.get(f"{space}/searches/{problems[0]['id']}").json()
    assert found["answer"]["status"] == "answered" and found["answer"]["passages_read"] == 1


def test_questions_stay_with_who_asked_them(client, other, space):
    done = search(client, space, "a private question")
    client.invite(space, other, "viewer")
    assert other.get(f"{space}/analytics").json()["searches"]["total"] == 1
    assert "private question" not in other.get(f"{space}/analytics").text
    assert other.get(f"{space}/searches").json() == []
    assert other.get(f"{space}/searches/{done['id']}").status_code == 404
    stranger = Client(app).sign_up("zoe@example.com", "Zoe")
    assert stranger.get(f"{space}/analytics").status_code == 404
    assert stranger.get(f"{stranger.workspace()}/searches/{done['id']}").status_code == 404
