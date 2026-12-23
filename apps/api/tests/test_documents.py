import hashlib
import time

import pytest
from conftest import API, FIXTURES

from archive_api import links, storage
from archive_api.models import Block, Document, Step, Version
from archive_api.services import pipeline


@pytest.fixture
def space(client):
    return client.workspace()


def latest(client, space, document_id):
    return client.get(f"{space}/documents/{document_id}").json()["versions"][0]


def test_a_pdf_goes_through_every_step(client, space, work):
    reply = client.upload(space, "corvane-report.pdf")
    assert reply.status_code == 201, reply.text
    document = reply.json()
    assert document["latest"]["status"] == "queued"
    assert document["title"] == "corvane report"
    work()
    found = client.get(f"{space}/documents/{document['id']}").json()
    version = found["versions"][0]
    assert version["status"] == "completed", version["error"]
    assert (version["pages"], version["language"]) == (4, "en")
    assert found["title"] == "Corvane Rock Lighthouse: engineering report"
    assert found["author"] == "Ines Halloran"
    assert found["current_id"] == version["id"]
    steps = {s["name"]: s for s in version["steps"]}
    assert steps["fetch"]["status"] == steps["ocr"]["status"] == "skipped"
    assert steps["extract"]["status"] == "done" and steps["extract"]["duration_ms"] > 0
    blocks = client.get(f"{space}/versions/{version['id']}/blocks").json()
    table = next(b for b in blocks["items"] if b["kind"] == "table")
    assert table["page"] == 3 and table["rows"][2] == ["1974", "4,015", "11"]


def test_every_format_is_processed(client, space, work):
    names = sorted(path.name for path in FIXTURES.iterdir())
    for name in names:
        assert client.upload(space, name).status_code == 201, name
    work()
    items = client.get(f"{space}/queue", params={"limit": 100}).json()["items"]
    assert {i["filename"]: (i["status"], i["error"]) for i in items} == dict.fromkeys(
        names, ("completed", "")
    )


def test_a_scan_is_read_with_ocr(client, space, work):
    document = client.upload(space, "keepers-log-scan.pdf").json()
    work()
    version = latest(client, space, document["id"])
    ocr = next(s for s in version["steps"] if s["name"] == "ocr")
    assert (ocr["status"], ocr["detail"]) == ("done", {"pages": [1]})
    blocks = client.get(f"{space}/versions/{version['id']}/blocks").json()["items"]
    assert "sailcloth" in " ".join(b["text"] for b in blocks)


def test_blocks_can_be_read_in_parts(client, space, work):
    document = client.upload(space, "wildlife.md").json()
    work()
    url = f"{space}/versions/{document['latest']['id']}/blocks"
    whole = client.get(url).json()
    first = client.get(url, params={"limit": 3}).json()["items"]
    rest = client.get(url, params={"after": first[-1]["position"]}).json()["items"]
    assert first + rest == whole["items"] and whole["total"] == len(whole["items"])


def test_the_same_file_is_not_added_twice(client, space, db):
    first = client.upload(space, "wildlife.md").json()
    second = client.upload(space, "copy.md", (FIXTURES / "wildlife.md").read_bytes())
    assert second.status_code == 409
    assert second.json()["detail"]["document_id"] == first["id"]
    assert db.query(Document).count() == 1
    assert client.upload(client.workspace("Other"), "wildlife.md").status_code == 201


@pytest.mark.parametrize(
    ("name", "content"), [("a.txt", b""), ("a.exe", b"hello"), ("a.docx", b"PK\x03\x04broken")]
)
def test_refused_files_leave_nothing_behind(client, space, db, name, content):
    reply = client.upload(space, name, content)
    assert reply.status_code == 415
    assert isinstance(reply.json()["detail"], str)
    assert db.query(Document).count() == db.query(Version).count() == 0


def test_a_damaged_file_fails_with_a_reason_and_can_be_retried(client, space, work):
    document = client.upload(space, "bad.pdf", b"%PDF-1.7\nnothing here").json()
    work()
    version = latest(client, space, document["id"])
    assert version["status"] == "failed" and "damaged" in version["error"]
    assert client.get(f"{space}/queue").json()["counts"] == {
        "working": 0,
        "failed": 1,
        "completed": 0,
    }
    assert client.post(f"{space}/versions/{version['id']}/retry").json()["status"] == "queued"
    work()
    assert latest(client, space, document["id"])["status"] == "failed"


def test_work_continues_after_a_crash(client, space, work, db, monkeypatch):
    """The first try stops after the file was checked. The second one starts at extraction."""
    document = client.upload(space, "wildlife.md").json()
    real = pipeline.ACTIONS["extract"]

    def crash(*_):
        raise SystemExit  # not an Exception, so nothing is written down, as in a real crash

    monkeypatch.setitem(pipeline.ACTIONS, "extract", crash)
    version = db.get(Version, document["latest"]["id"])
    with pytest.raises(SystemExit):
        pipeline.execute(version.id)
    db.expire_all()
    assert version.status == "extracting"
    monkeypatch.setitem(pipeline.ACTIONS, "extract", real)
    assert pipeline.recover() == 1
    work()
    db.expire_all()
    steps = {s.name: s for s in version.steps}
    assert version.status == "completed"
    assert (steps["store"].attempts, steps["extract"].attempts) == (1, 2)


def test_running_a_version_twice_changes_nothing(client, space, work, db):
    document = client.upload(space, "wildlife.md").json()
    work()
    version_id = document["latest"]["id"]
    before = [(b.position, b.text) for b in db.query(Block).order_by(Block.position)]
    assert client.post(f"{space}/versions/{version_id}/reprocess").status_code == 200
    work()
    db.expire_all()
    after = [(b.position, b.text) for b in db.query(Block).order_by(Block.position)]
    assert before == after
    assert db.query(Step).filter_by(version_id=version_id, name="extract").count() == 1


def test_a_version_is_processed_by_one_worker_at_a_time(client, space, db, monkeypatch):
    document = client.upload(space, "wildlife.md").json()
    version = db.get(Version, document["latest"]["id"])
    calls = []

    def nested(session, current):
        calls.append(1)
        if len(calls) == 1:
            pipeline.execute(current.id)  # a second worker with the same message
        return {}

    monkeypatch.setitem(pipeline.ACTIONS, "extract", nested)
    pipeline.execute(version.id)
    assert len(calls) == 1


def test_new_versions_keep_the_old_ones(client, space, work):
    document = client.upload(space, "a.txt", b"The tower is white and very tall.").json()
    work()
    url = f"{space}/documents/{document['id']}"
    same = client.post(
        f"{url}/upload", files={"file": ("a.txt", b"The tower is white and very tall.")}
    )
    assert same.status_code == 409
    changed = client.post(
        f"{url}/upload", files={"file": ("a.txt", b"The tower is red and very tall.")}
    )
    assert changed.status_code == 201
    assert client.get(url).json()["current_id"] == document["latest"]["id"]  # until it is ready
    work()
    found = client.get(url).json()
    assert [v["number"] for v in found["versions"]] == [2, 1]
    assert found["current_id"] == found["versions"][0]["id"]
    old = client.get(f"{space}/versions/{document['latest']['id']}/blocks").json()["items"]
    assert "white" in old[0]["text"]


def test_a_failed_version_does_not_replace_a_good_one(client, space, work):
    document = client.upload(space, "a.txt", b"The tower is white and very tall.").json()
    work()
    url = f"{space}/documents/{document['id']}"
    client.post(f"{url}/upload", files={"file": ("a.pdf", b"%PDF-1.7 broken")})
    work()
    found = client.get(url).json()
    assert found["versions"][0]["status"] == "failed"
    assert found["current_id"] == document["latest"]["id"]


def test_notes(client, space, work):
    note = client.post(
        f"{space}/notes", json={"title": "Ideas", "content": "# Lamp\n\nCheck it."}
    ).json()
    work()
    url = f"{space}/notes/{note['id']}"
    assert client.get(url).json()["content"] == "# Lamp\n\nCheck it."
    same = client.put(url, json={"title": "Better ideas", "content": "# Lamp\n\nCheck it."}).json()
    assert (same["title"], same["latest"]["number"]) == ("Better ideas", 1)
    assert (
        client.put(url, json={"title": "Better ideas", "content": "Changed"}).json()["latest"][
            "number"
        ]
        == 2
    )
    work()
    assert client.get(f"{space}/documents/{note['id']}").json()["title"] == "Better ideas"


def test_filters_and_facets(client, space, work):
    report = client.upload(space, "corvane-report.pdf").json()
    client.upload(space, "wildlife.md")
    work()
    client.patch(
        f"{space}/documents/{report['id']}",
        json={"tags": ["Power", "power "], "category": "Reports"},
    )

    def titles(**params):
        return [d["title"] for d in client.get(f"{space}/documents", params=params).json()["items"]]

    assert len(titles()) == 2
    assert (
        titles(q="halloran")
        == titles(tag="power")
        == titles(kind="pdf")
        == titles(category="Reports")
    )
    assert titles(q="birds") == ["Birds of Corvane Rock"]
    assert titles(q="%") == titles(status="failed") == []
    assert titles(sort="title")[0].startswith("Birds")
    facets = client.get(f"{space}/facets").json()
    assert facets["tags"] == [{"value": "power", "count": 1}]
    assert {k["value"] for k in facets["kinds"]} == {"pdf", "md"}


def test_collections_are_a_tree(client, space, work):
    def create(name, parent=None):
        return client.post(f"{space}/collections", json={"name": name, "parent_id": parent}).json()[
            "id"
        ]

    systems = create("Information Systems")
    databases = create("Databases", systems)
    document = client.upload(space, "wildlife.md", collection_id=databases).json()
    listing = client.get(f"{space}/documents", params={"collection": systems}).json()
    assert [d["id"] for d in listing["items"]] == [document["id"]]
    loop = client.patch(f"{space}/collections/{systems}", json={"parent_id": databases})
    assert loop.status_code == 409
    assert (
        client.patch(f"{space}/collections/{databases}", json={"parent_id": None}).status_code
        == 200
    )
    assert client.get(f"{space}/documents", params={"collection": systems}).json()["total"] == 0
    ids = {"ids": [document["id"]]}
    assert client.post(f"{space}/collections/{systems}/documents", json=ids).status_code == 204
    assert client.post(f"{space}/collections/{systems}/documents", json=ids).status_code == 204
    held = client.get(f"{space}/documents/{document['id']}").json()["collections"]
    assert {c["name"] for c in held} == {"Information Systems", "Databases"}
    assert (
        client.post(f"{space}/collections/{systems}/documents/remove", json=ids).status_code == 204
    )
    assert client.delete(f"{space}/collections/{databases}").status_code == 204
    assert client.get(f"{space}/documents").json()["total"] == 1


def test_downloads_use_links_that_expire(client, anonymous, space, monkeypatch):
    document = client.upload(space, "corvane-report.pdf").json()
    url = client.post(f"{space}/versions/{document['latest']['id']}/link").json()["url"]
    reply = anonymous.get(url)
    assert reply.content == (FIXTURES / "corvane-report.pdf").read_bytes()
    assert reply.headers["content-disposition"].startswith("inline")
    assert "sandbox" in reply.headers["content-security-policy"]
    head, _, signature = url.rpartition(".")
    assert anonymous.get(f"{head}.{'A' * len(signature)}").status_code == 404
    assert anonymous.get(f"{API}/files/nonsense").status_code == 404
    monkeypatch.setattr(links.time, "time", lambda now=time.time(): now + 3600)
    assert anonymous.get(url).status_code == 404


def test_web_pages_never_open_as_pages(client, anonymous, space):
    document = client.upload(space, "hostile-page.html").json()
    url = client.post(f"{space}/versions/{document['latest']['id']}/link").json()["url"]
    headers = anonymous.get(url).headers
    assert headers["content-disposition"].startswith("attachment")
    assert headers["content-type"] == "application/octet-stream"


def test_deleting_keeps_a_file_that_another_document_uses(client, space, work):
    content = b"The tower is white and very tall."
    first = client.upload(space, "a.txt", content).json()
    work()
    url = f"{space}/documents/{first['id']}"
    client.post(f"{url}/upload", files={"file": ("a.txt", b"A new text for the tower page.")})
    work()
    second = client.upload(
        space, "b.txt", content
    )  # the first one has moved on, so it is not a copy
    assert second.status_code == 201
    key = f"{space.rsplit('/', 1)[1]}/originals/{hashlib.sha256(content).hexdigest()}"
    assert client.delete(url).status_code == 204
    assert storage.exists(key)
    client.delete(f"{space}/documents/{second.json()['id']}")
    assert not storage.exists(key)


def test_nothing_leaks_to_other_people(client, other, space, work):
    document = client.upload(space, "wildlife.md").json()
    collection = client.post(f"{space}/collections", json={"name": "A"}).json()["id"]
    work()
    theirs = other.workspace("Theirs")
    did, vid = document["id"], document["latest"]["id"]
    for path in (f"documents/{did}", f"versions/{vid}", f"versions/{vid}/blocks"):
        assert client.get(f"{space}/{path}").status_code == 200, path
        assert other.get(f"{space}/{path}").status_code == 404, path
        assert other.get(f"{theirs}/{path}").status_code == 404, path  # through their own workspace
    ids = {"ids": [did]}
    for method, path, body in (
        ("DELETE", f"documents/{did}", None),
        ("PATCH", f"documents/{did}", {"title": "x"}),
        ("POST", f"versions/{vid}/link", None),
        ("POST", f"versions/{vid}/reprocess", None),
        ("PATCH", f"collections/{collection}", {"name": "x"}),
        ("POST", f"collections/{collection}/documents", ids),
        ("POST", "collections", {"name": "x", "parent_id": collection}),
        ("POST", "notes", {"title": "x", "content": "x", "collection_id": collection}),
    ):
        assert other.request(method, f"{theirs}/{path}", json=body).status_code == 404, path
    mine = other.post(f"{theirs}/collections", json={"name": "B"}).json()["id"]
    other.post(f"{theirs}/collections/{mine}/documents", json=ids)
    assert other.get(f"{theirs}/documents", params={"collection": mine}).json()["total"] == 0


def test_viewers_only_read(client, other, space):
    document = client.upload(space, "wildlife.md").json()
    client.invite(space, other, "viewer")
    assert other.get(f"{space}/documents/{document['id']}").status_code == 200
    assert other.upload(space, "keepers.csv").status_code == 403
    assert other.delete(f"{space}/documents/{document['id']}").status_code == 403
    assert other.post(f"{space}/collections", json={"name": "x"}).status_code == 403
