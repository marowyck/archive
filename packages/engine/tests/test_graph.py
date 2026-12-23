from __future__ import annotations

import pytest

from archive_engine.graph import check, entity_key

TEXT = (
    "Corvane Rock Lighthouse was designed by Tobias Merrin. He chose granite.\n"
    "The lamp depends on a battery bank."
)
LIGHTHOUSE = {"name": "Corvane Rock Lighthouse", "kind": "project"}
MERRIN = {"name": "tobias merrin", "kind": "person"}
DESIGNED = {
    "source": "Corvane Rock Lighthouse",
    "target": "Tobias Merrin",
    "kind": "developed_by",
    "quote": "designed by Tobias Merrin",
}


def found(entities, relations=()):
    return check({"entities": list(entities), "relations": list(relations)}, TEXT)


def test_what_is_in_the_text_is_kept_as_it_is_written():
    result = found([LIGHTHOUSE, MERRIN], [DESIGNED])
    assert [e.name for e in result.entities] == ["Corvane Rock Lighthouse", "Tobias Merrin"]
    [relation] = result.relations
    assert (relation.source, relation.target, relation.kind) == (0, 1, "developed_by")
    sentence = "Corvane Rock Lighthouse was designed by Tobias Merrin."
    assert TEXT[relation.start : relation.end] == sentence
    assert result.rejected == 0


@pytest.mark.parametrize(
    "entity",
    [
        {"name": "Ada Lovelace", "kind": "person"},
        {"name": "He", "kind": "person"},
        {"name": "granite", "kind": "mineral"},
        {"name": "", "kind": "person"},
        {"name": 3, "kind": "person"},
        {"kind": "person"},
        {"name": "battery bank", "kind": "organization"},
        {"name": "granite", "kind": "date"},
    ],
)
def test_entities_that_are_not_there_are_rejected(entity):
    result = found([entity])
    assert result.entities == [] and result.rejected == 1


@pytest.mark.parametrize(
    "change",
    [
        {"quote": "built by Tobias Merrin"},
        {"quote": "The lamp depends on a battery bank"},  # real, but about something else
        {"kind": "married_to"},
        {"target": "Ada Lovelace"},
        {"target": "Corvane Rock Lighthouse"},
        {"quote": None},
    ],
)
def test_relations_without_evidence_are_rejected(change):
    result = found([LIGHTHOUSE, MERRIN], [DESIGNED | change])
    assert result.relations == [] and result.rejected == 1


def test_the_kinds_of_a_relation_must_make_sense():
    text = "The lighthouse opened on 14 March 1887 with a lamp of 48 volts."
    entities = [
        {"name": "lighthouse", "kind": "project"},
        {"name": "14 March 1887", "kind": "date"},
        {"name": "48 volts", "kind": "technology"},
    ]
    opened = {"source": "lighthouse", "target": "14 March 1887", "quote": "opened on 14 March 1887"}
    result = check({"entities": entities, "relations": [opened | {"kind": "located_in"}]}, text)
    assert len(result.entities) == 1 and result.relations == [] and result.rejected == 2
    result = check({"entities": entities, "relations": [opened | {"kind": "related_to"}]}, text)
    assert len(result.relations) == 1


def test_headings_quantities_and_ordinary_words_are_left_out():
    text = (
        "## Monthly tasks\n\nThe boat brings 410 kilograms and 1,240 birds since 1974, by VHF 16."
    )
    entities = [
        {"name": "Monthly tasks", "kind": "concept"},
        {"name": "boat", "kind": "technology"},
        {"name": "410 kilograms", "kind": "date"},
        {"name": "1,240", "kind": "date"},
        {"name": "1974", "kind": "date"},
        {"name": "VHF 16", "kind": "technology"},
    ]
    result = check({"entities": entities}, text)
    assert [e.name for e in result.entities] == ["1974", "VHF 16"]


def test_an_ordinary_word_stays_when_a_relation_needs_it():
    text = "The Pumping Station depends on electricity."
    entities = [
        {"name": "Pumping Station", "kind": "project"},
        {"name": "electricity", "kind": "concept"},
    ]
    depends = {
        "source": "Pumping Station",
        "target": "electricity",
        "kind": "depends_on",
        "quote": "The Pumping Station depends on electricity",
    }
    result = check({"entities": entities, "relations": [depends]}, text)
    assert len(result.entities) == 2 and len(result.relations) == 1


def test_the_quotation_names_both_sides_or_refers_to_one():
    text = "Corvane Lighthouse is old. It was designed by Tobias Merrin. A dog met Tobias Merrin."
    entities = [
        {"name": "Corvane Lighthouse", "kind": "project"},
        {"name": "Tobias Merrin", "kind": "person"},
    ]
    said = {"source": "Corvane Lighthouse", "target": "Tobias Merrin", "kind": "developed_by"}

    def relations(quote):
        return check({"entities": entities, "relations": [said | {"quote": quote}]}, text).relations

    assert len(relations("It was designed by Tobias Merrin")) == 1
    assert relations("A dog met Tobias Merrin") == []


def test_a_name_inside_another_name_is_not_named():
    text = "Corvane Rock Lighthouse was lit in 1887. The Rock is small."
    entities = [
        {"name": "Corvane Rock Lighthouse", "kind": "project"},
        {"name": "Rock", "kind": "place"},
    ]
    said = {"source": "Corvane Rock Lighthouse", "target": "Rock", "kind": "located_in"}
    relation = said | {"quote": "Corvane Rock Lighthouse was lit in 1887"}
    assert check({"entities": entities, "relations": [relation]}, text).relations == []


def test_the_short_name_of_a_person_is_the_same_person():
    text = "Charles Babbage was born in London. Babbage planned the Analytical Engine."
    entities = [
        {"name": "Babbage", "kind": "person"},
        {"name": "Analytical Engine", "kind": "technology"},
        {"name": "Charles Babbage", "kind": "person"},
    ]
    planned = {
        "source": "Analytical Engine",
        "target": "Babbage",
        "kind": "developed_by",
        "quote": "Babbage planned the Analytical Engine",
    }
    result = check({"entities": entities, "relations": [planned]}, text)
    assert [e.name for e in result.entities] == ["Analytical Engine", "Charles Babbage"]
    assert [(r.source, r.target) for r in result.relations] == [(0, 1)]


def test_a_short_name_that_can_be_two_people_stays_alone():
    text = "Ada Smith and John Smith arrived. Smith left."
    entities = [{"name": n, "kind": "person"} for n in ("Ada Smith", "John Smith", "Smith")]
    assert len(check({"entities": entities}, text).entities) == 3


def test_repeated_items_count_once():
    result = found([LIGHTHOUSE, LIGHTHOUSE, MERRIN], [DESIGNED, DESIGNED])
    assert (len(result.entities), len(result.relations), result.rejected) == (2, 1, 0)


def test_the_same_name_in_other_forms():
    assert entity_key("The Analytical  Engine") == entity_key("analytical engine")
    assert entity_key("São Paulo") == "sao paulo"
    assert entity_key("C++") != entity_key("C")
    assert entity_key("The") == "the"


@pytest.mark.parametrize("bad", [None, [], "x", {}, {"entities": 1, "relations": [2]}])
def test_answers_with_the_wrong_shape_are_empty(bad):
    result = check(bad, TEXT)
    assert result.entities == [] and result.relations == []
