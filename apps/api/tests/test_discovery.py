from __future__ import annotations

import pytest
from conftest import Client, FakeModel
from sqlalchemy import select

from archive_api.language_models import ModelError
from archive_api.main import app
from archive_api.models import Comparison, Entity, Mention, Reading, Version

pytestmark = pytest.mark.usefixtures("read_each_file_once")

SURVEY = "The survey of 2022 counted 1,240 pairs of storm petrels on the rock.\n"
REPORT = "The survey of 2022 counted 1,900 pairs of storm petrels on the rock.\n"
BATTERY = "The battery bank has a voltage of 48 volts and feeds the drive motors of the lamp.\n"


@pytest.fixture
def space(client):
    return client.workspace()


def note(client, space, title, content):
    reply = client.post(f"{space}/notes", json={"title": title, "content": content})
    assert reply.status_code == 201, reply.text
    return reply.json()["id"]


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    for module in ("services.discovery", "routers.discovery"):
        monkeypatch.setattr(f"archive_api.{module}.get_model", lambda: fake)
    return fake


SAID = {
    "first_quote": "1,240 pairs of storm petrels",
    "second_quote": "1,900 pairs of storm petrels",
    "disagreement": "They give different counts for the same survey.",
    "contradiction": True,
}


def look(client, space, work):
    reply = client.post(f"{space}/contradictions")
    assert reply.status_code == 202, reply.text
    work()
    return reply.json()["pairs"], client.get(f"{space}/contradictions").json()


def test_similar_documents_show_the_passages(client, space, work):
    survey = note(client, space, "Survey", SURVEY)
    note(client, space, "Report", REPORT)
    note(client, space, "Power", BATTERY)
    work()
    found = client.get(f"{space}/documents/{survey}/related").json()
    [similar] = found["similar"]
    assert similar["title"] == "Report" and similar["passages"] == 1
    [pair] = similar["pairs"]
    assert "1,240" in pair["here"]["quote"] and "1,900" in pair["there"]["quote"]
    assert found["complements"] == []


def test_a_licence_repeated_everywhere_joins_nothing(client, space, work, model):
    licence = "This text is distributed under the terms of the public licence, number {}."
    ids = [note(client, space, f"Text {i}", licence.format(i)) for i in range(5)]
    work()
    assert client.get(f"{space}/documents/{ids[0]}/related").json()["similar"] == []
    assert look(client, space, work)[0] == 0


def test_documents_about_the_same_things_complement_each_other(client, space, work, db):
    survey = note(client, space, "Survey", SURVEY)
    note(client, space, "Power", BATTERY)
    work()
    workspace_id = space.split("/")[-1]
    entities = [
        Entity(workspace_id=workspace_id, name=n, kind=k)
        for n, k in (("Corvane Rock", "place"), ("Tobias Merrin", "person"), ("1974", "date"))
    ]
    db.add_all(entities)
    for version in db.scalars(select(Version)).all():
        reading = Reading(
            workspace_id=workspace_id, version_id=version.id, start=0, end=10, digest="x",
            status="done",
        )  # fmt: skip
        db.add(reading)
        db.flush()
        db.add_all(Mention(reading_id=reading.id, entity_id=e.id, start=0, end=5) for e in entities)
    db.commit()
    found = client.get(f"{space}/documents/{survey}/related").json()
    assert found["similar"] == []
    [other] = found["complements"]
    assert other["title"] == "Power"
    assert [e["name"] for e in other["entities"]] == ["Corvane Rock", "Tobias Merrin"]
    recurring = client.get(f"{space}/recurring").json()
    assert {(e["name"], e["documents"]) for e in recurring} >= {("Corvane Rock", 2)}


def test_topics_have_names_and_examples(client, space, work):
    for i in range(4):
        note(
            client,
            space,
            f"Birds {i}",
            f"Storm petrels nest on the cliffs in summer. Petrels, count {i}.",
        )
        note(
            client,
            space,
            f"Power {i}",
            f"The battery feeds the motors of the lamp. Batteries, test {i}.",
        )
    work()
    found = client.get(f"{space}/topics").json()
    assert found["passages"] == found["read"] == 8
    names = [set(topic["words"]) for topic in found["topics"]]
    assert any("petrels" in n for n in names) and any(
        "battery" in n or "batteries" in n for n in names
    )
    assert not any({"with", "the", "petrels", "battery"} <= n for n in names)
    assert found["topics"][0]["examples"][0]["quote"]
    assert client.get(f"{space}/topics").json() == found  # from the cache


def test_an_empty_workspace_has_nothing_to_discover(client, space):
    assert client.get(f"{space}/topics").json()["topics"] == []
    assert client.get(f"{space}/recurring").json() == []
    assert client.get(f"{space}/contradictions").json()["items"] == []


def test_a_contradiction_quotes_both_sides(client, space, work, model, db):
    note(client, space, "Survey", SURVEY)
    note(client, space, "Report", REPORT)
    note(client, space, "Power", BATTERY)
    work()
    model.replies = [SAID]
    pairs, found = look(client, space, work)
    assert pairs == 1 and found["done"] == 1
    [item] = found["items"]
    assert [side["quote"] for side in item["sides"]] == [SAID["first_quote"], SAID["second_quote"]]
    for side in item["sides"]:
        assert (
            db.get(Version, side["version_id"]).text[side["start"] : side["end"]] == side["quote"]
        )
    assert look(client, space, work)[0] == 0  # not compared twice
    assert client.post(f"{space}/contradictions/{item['id']}/dismiss").status_code == 204
    assert client.get(f"{space}/contradictions").json()["items"] == []


@pytest.mark.parametrize(
    "change",
    [
        {"first_quote": "2,000 pairs of albatrosses"},
        {"second_quote": ""},
        {"contradiction": False},
        {"contradiction": "yes"},
        {"first_quote": "pairs of storm petrels", "second_quote": "pairs of storm petrels"},
    ],
)
def test_a_contradiction_without_proof_is_not_shown(client, space, work, model, change):
    note(client, space, "Survey", SURVEY)
    note(client, space, "Report", REPORT)
    work()
    model.replies = [SAID | change]
    assert look(client, space, work)[1]["items"] == []


def test_only_current_versions_contradict(client, space, work, model):
    survey = note(client, space, "Survey", SURVEY)
    note(client, space, "Report", REPORT)
    work()
    model.replies = [SAID]
    assert len(look(client, space, work)[1]["items"]) == 1
    client.put(
        f"{space}/notes/{survey}", json={"title": "Survey", "content": REPORT + "\nChecked."}
    )
    work()
    assert client.get(f"{space}/contradictions").json()["items"] == []


def test_a_failed_comparison_can_be_tried_again(client, space, work, model, db):
    note(client, space, "Survey", SURVEY)
    note(client, space, "Report", REPORT)
    work()
    model.replies = [ModelError("The model server could not be reached.")]
    _, found = look(client, space, work)
    assert found["failed"] == 1 and "could not be reached" in found["error"]
    model.replies = [SAID]
    assert len(look(client, space, work)[1]["items"]) == 1
    assert len(db.scalars(select(Comparison)).all()) == 1


def test_versions_are_compared(client, space, work):
    first = SURVEY + "\nIt was written by hand.\n\n" + BATTERY
    second = SURVEY.replace("1,240", "1,250") + "\n" + BATTERY + "\nA new last line appears here.\n"
    document = note(client, space, "Survey", first)
    work()
    client.put(f"{space}/notes/{document}", json={"title": "Survey", "content": second})
    work()
    versions = client.get(f"{space}/documents/{document}").json()["versions"]
    new, old = versions
    found = client.get(f"{space}/versions/{old['id']}/compare/{new['id']}").json()
    assert found["counts"] == {"same": 1, "changed": 1, "added": 1, "removed": 1}
    changed = next(c for c in found["changes"] if c["kind"] == "changed")
    assert ["removed", "1,240"] in changed["parts"] and ["added", "1,250"] in changed["parts"]
    assert found["passages"]["total"] >= 1
    assert (found["before"]["number"], found["after"]["number"]) == (1, 2)


def test_roles_and_other_workspaces(client, other, space, work, model):
    first = note(client, space, "Survey", SURVEY)
    note(client, space, "Report", REPORT)
    work()
    model.replies = [SAID]
    _, found = look(client, space, work)
    stranger = Client(app).sign_up("zoe@example.com", "Zoe")
    theirs = stranger.workspace()
    versions = [side["version_id"] for side in found["items"][0]["sides"]]
    assert stranger.get(f"{theirs}/documents/{first}/related").status_code == 404
    assert stranger.get(f"{theirs}/versions/{versions[0]}/compare/{versions[0]}").status_code == 404
    assert client.get(f"{space}/versions/{versions[0]}/compare/{versions[1]}").status_code == 404
    dismiss = f"contradictions/{found['items'][0]['id']}/dismiss"
    assert stranger.post(f"{theirs}/{dismiss}").status_code == 404
    client.invite(space, other, "viewer")
    assert len(other.get(f"{space}/contradictions").json()["items"]) == 1
    assert other.post(f"{space}/contradictions").status_code == 403
    assert other.post(f"{space}/{dismiss}").status_code == 403


def test_without_a_model_it_says_so(client, space):
    reply = client.post(f"{space}/contradictions")
    assert reply.status_code == 409 and "No language model" in reply.json()["detail"]
