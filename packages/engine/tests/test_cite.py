from __future__ import annotations

import json

import pytest

from archive_engine.cite import Citation, draft, locate, verify

PASSAGES = [
    "Failures peaked in 1974, when salt water entered\nthe cable shaft. The shaft was sealed.",
    "O faroleiro João mediu 3,870 horas — “sem falhas”.",
]


@pytest.mark.parametrize(
    ("quote", "found"),
    [
        ("Failures peaked in 1974", "Failures peaked in 1974"),
        ("salt water entered the cable shaft", "salt water entered\nthe cable shaft"),
        ('"FAILURES PEAKED in 1974..."', "Failures peaked in 1974"),
    ],
)
def test_a_quotation_is_found_where_it_is(quote, found):
    start, end = locate(quote, PASSAGES[0])
    assert PASSAGES[0][start:end] == found


def test_marks_and_accents_can_differ():
    start, end = locate('faroleiro Joao mediu 3,870 horas - "sem falhas"', PASSAGES[1])
    assert PASSAGES[1][start:end] == "faroleiro João mediu 3,870 horas — “sem falhas"


@pytest.mark.parametrize(
    "quote",
    [
        "Failures peaked in 1975",
        "Failures peaked when salt water entered",
        "salt water entered a cable shaft",
        "ailures peaked in",
        "the",
        "",
        "...",
    ],
)
def test_almost_right_is_wrong(quote):
    assert locate(quote, PASSAGES[0]) is None


def answer(*statements):
    return {"statements": [{"text": t, "citations": c} for t, c in statements]}


def test_only_real_quotations_stay():
    good = {"source": 1, "quote": "Failures peaked in 1974"}
    invented = {"source": 1, "quote": "The tower collapsed in 1974"}
    [first, second, third] = verify(
        answer(("They peaked in 1974.", [good, invented]), ("It fell.", [invented]), ("Hm.", [])),
        PASSAGES,
    )
    assert first.citations == [Citation(0, 0, 23)] and first.problems == []
    assert second.citations == [] and second.problems == ["wrong_quote"]
    assert third.problems == ["no_source"]


def test_a_wrong_source_number_is_corrected():
    for number in (2, 9, 0, -1, None, "1"):
        [statement] = verify(
            answer(("x", [{"source": number, "quote": "shaft was sealed"}])), PASSAGES
        )
        assert statement.citations[0].source == 0


def test_a_number_that_is_not_in_the_source_is_reported():
    quote = [{"source": 1, "quote": "Failures peaked in 1974"}]
    assert verify(answer(("There were 11 in 1974.", quote)), PASSAGES)[0].problems == ["number"]
    assert verify(answer(("There were 11.", quote)), PASSAGES, "Were there 11?")[0].problems == []


@pytest.mark.parametrize(
    "bad",
    [None, [], "text", {}, {"statements": "x"}, {"statements": [1, {"text": 3}, {"text": " "}]}],
)
def test_answers_with_the_wrong_shape_are_empty(bad):
    assert verify(bad, PASSAGES) == []


def test_a_draft_is_readable_at_every_point():
    text = json.dumps(
        answer(('He said "stop" \\ café\n', [{"source": 1, "quote": "x"}]), ("Two.", []))
    )
    seen = [draft(text[:i]) for i in range(len(text) + 1)]
    assert seen[-1] == 'He said "stop" \\ café Two.'
    assert all(seen[-1].startswith(part.rstrip()) for part in seen)


FEES = "The fees of the office amount to two thousand pounds a year. Mr. Croker received them."


@pytest.mark.parametrize(
    ("text", "about", "problems"),
    [
        # A real answer of a small model. The words exist, and are about someone else.
        ("The salary of Ada Lovelace was two thousand pounds.", "", ["name"]),
        ("Lovelace received two thousand pounds.", "", ["name"]),
        ("Mr. Croker received two thousand pounds.", "", []),
        ("Croker's fees were two thousand pounds.", "", []),
        ("Babbage says the fees were two thousand pounds.", "Life, by Charles Babbage", []),
        ("Fees amount to two thousand pounds.", "", []),
        ("Die Gebühren des Amtes betragen zweitausend Pfund im Jahr.", "", []),
    ],
)
def test_a_name_that_is_not_in_the_source_is_reported(text, about, problems):
    reply = {"statements": [{"text": text, "citations": [
        {"source": 1, "quote": "two thousand pounds a year"}]}]}  # fmt: skip
    question = "What did Ada Lovelace and Babbage earn?"
    (statement,) = verify(reply, [FEES], question, [about])
    assert statement.problems == problems


def test_a_sentence_said_twice_is_one_with_both_sources():
    def said(quote, source):
        return {"text": "It is two thousand.", "citations": [{"source": source, "quote": quote}]}

    reply = {"statements": [said("not there at all", 1), said("two thousand pounds", 1),
                            said("about two thousand", 2)]}  # fmt: skip
    (statement,) = verify(reply, [FEES, "It was about two thousand."])
    assert [c.source for c in statement.citations] == [0, 1] and statement.problems == []
