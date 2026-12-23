"""Checks the entities and relations that a model found in a passage.

An entity counts only if its name is in the passage. A relation counts only if both of its entities
are there and the sentence that shows it is there too, naming at least one of them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .cite import locate
from .normalize import fold

ENTITY_KINDS = ("person", "organization", "place", "project", "technology", "concept", "event",
                "publication", "date")  # fmt: skip
RELATION_KINDS = ("developed_by", "belongs_to", "depends_on", "located_in", "cites", "complements",
                  "contradicts", "application_of", "evolution_of", "related_to")  # fmt: skip
# What each side of a relation can be. A small model chooses kinds that make no sense, such as a
# lighthouse located in a day.
_THINGS = {"project", "technology", "concept", "publication", "event"}
_ALL = set(ENTITY_KINDS) - {"date"}
_SIDES: dict[str, tuple[set[str], set[str]]] = {
    "developed_by": (_THINGS | {"organization", "place"}, {"person", "organization"}),
    "belongs_to": (_ALL, _ALL - {"person"}),
    "depends_on": (_ALL - {"person"}, _ALL),
    "located_in": (_ALL, {"place"}),
    "cites": ({"publication", "person"}, {"publication", "person"}),
    "complements": (_THINGS, _THINGS),
    "contradicts": (_THINGS | {"person"}, _THINGS | {"person"}),
    "application_of": (_THINGS, _THINGS),
    "evolution_of": (_ALL - {"person"}, _ALL - {"person"}),
    "related_to": (set(ENTITY_KINDS), set(ENTITY_KINDS)),
}
_NAMED = {"person", "organization", "place"}  # written with a capital, where there are capitals
_YEAR = re.compile(r"(?<![\d.,])(1\d{3}|20\d{2})(?![\d.,]*\d)(?!\s*[a-z%°])")
# "It was designed by Tobias Merrin" can be about what the passage is about.
_REFERS = re.compile(
    r"\W*(it|its|he|his|she|her|they|their|this|these|the (?:former|latter)|ele|ela|eles|elas|este|"
    r"esta|foi)\b",
    re.IGNORECASE,
)
_ARTICLES = re.compile(r"^(?:the|an?|os?|as?|uma?|el|la|los|las|le|les|der|die|das)\s+")
_PRONOUNS = {"he", "she", "it", "they", "we", "you", "this", "that", "these", "those", "who",
             "ele", "ela", "eles", "elas", "isso", "este", "esta"}  # fmt: skip


@dataclass(slots=True)
class Entity:
    name: str
    kind: str
    start: int  # where it is first named, inside the passage
    end: int


@dataclass(slots=True)
class Relation:
    source: int  # position in the list of entities
    target: int
    kind: str
    start: int  # the sentence that shows it
    end: int


@dataclass(slots=True)
class Found:
    entities: list[Entity] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    rejected: int = 0  # what the model said and the passage does not


def entity_key(name: str) -> str:
    """The same for "The Analytical Engine" and "analytical engine"."""
    key = " ".join(re.sub(r"[^\w\s+#]", " ", fold(name).lower()).split())
    return _ARTICLES.sub("", key) or key


def _is_entity(name: str, kind: str) -> bool:
    if kind == "date":
        return bool(_YEAR.search(name))
    if not any(c.isalpha() for c in name) or (name[0].isdigit() and " " in name):
        return False  # "48 volts" is a quantity
    return not (kind in _NAMED and name.islower())


_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[^\W\d_a-z])|\n+")


def _whole_sentence(start: int, end: int, text: str) -> tuple[int, int]:
    """Models copy "designed by Tobias Merrin". The sentence around it says what was designed."""
    first, last = 0, len(text)
    for boundary in _BOUNDARY.finditer(text):
        if boundary.end() <= start:
            first = boundary.end()
        elif boundary.start() >= end:
            last = boundary.start()
            break
    return (first, last) if last - first <= 500 else (start, end)


def _is_named(names: tuple[str, ...], others: tuple[str, ...], sentence: str) -> bool:
    """ "Corvane Rock Lighthouse was lit" does not name "Rock"."""
    for other in others:
        span = locate(other, sentence, shortest=2)
        if span and any(n.lower() in other.lower() and n.lower() != other.lower() for n in names):
            sentence = sentence[: span[0]] + " | " + sentence[span[1] :]
    return any(locate(name, sentence, shortest=2) for name in names)


def _only_a_heading(name: str, text: str) -> bool:
    """ "Monthly tasks" on a line of its own is a title of the document, not something in it."""
    lines = [line for line in text.splitlines() if name.lower() in line.lower()]
    return bool(lines) and all(line.strip("#*: \t").lower() == name.lower() for line in lines)


def _leave_out_ordinary_words(found: Found) -> None:
    """A single common word, such as "boat", is only worth keeping when a relation needs it."""
    used = {i for relation in found.relations for i in (relation.source, relation.target)}
    kept = [
        i
        for i, entity in enumerate(found.entities)
        if i in used or entity.kind == "date" or " " in entity.name or not entity.name.islower()
    ]
    position = {old: new for new, old in enumerate(kept)}
    found.entities = [found.entities[i] for i in kept]
    found.relations = [
        Relation(position[r.source], position[r.target], r.kind, r.start, r.end)
        for r in found.relations
    ]


def _join_short_names(found: Found, places: dict[str, int]) -> None:
    """ "Babbage" is "Charles Babbage" when one passage has both. Only for people: an "Engine" is
    not always the "Difference Engine"."""
    people = {key for key, i in places.items() if found.entities[i].kind == "person"}
    whole = {}
    for key in people:
        longer = [k for k in people if k != key and set(key.split()) < set(k.split())]
        whole[key] = longer[0] if len(longer) == 1 else key
    kept = [key for key in places if whole.get(key, key) == key]
    entities = [found.entities[places[key]] for key in kept]
    position = {key: i for i, key in enumerate(kept)}
    for key in list(places):
        target = whole.get(key, key)
        places[key] = position.get(target, position.get(whole.get(target, target), -1))
    found.entities = entities


def check(answer: Any, text: str) -> Found:
    """`answer` is what a model returned, so nothing about its shape is taken for granted."""
    found, places = Found(), dict[str, int]()

    def items(name: str) -> list[dict[str, Any]]:
        value = answer.get(name) if isinstance(answer, dict) else None
        return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []

    for item in items("entities"):
        name, kind = item.get("name"), item.get("kind")
        if not isinstance(name, str) or kind not in ENTITY_KINDS:
            found.rejected += 1
            continue
        key = entity_key(name)
        if key in places:
            continue
        span = locate(name, text, shortest=2)
        written = " ".join(text[slice(*span)].split()) if span else ""
        good = key and key not in _PRONOUNS and len(name) <= 120
        if not span or not good or not _is_entity(written, kind) or _only_a_heading(written, text):
            found.rejected += 1
            continue
        places[key] = len(found.entities)
        found.entities.append(Entity(written, kind, *span))

    _join_short_names(found, places)
    seen = set()
    for item in items("relations"):
        source, target = (places.get(entity_key(str(item.get(k)))) for k in ("source", "target"))
        kind, quote = item.get("kind"), item.get("quote")
        span = locate(quote, text) if isinstance(quote, str) else None
        if source is None or target is None or source == target or not span:
            found.rejected += 1
            continue
        span = _whole_sentence(*span, text)
        sentence = text[slice(*span)]
        ends = [
            (str(item["source"]), found.entities[source].name),
            (str(item["target"]), found.entities[target].name),
        ]
        named = [_is_named(ends[0], ends[1], sentence), _is_named(ends[1], ends[0], sentence)]
        named = all(named) or (any(named) and _REFERS.match(sentence))
        kinds = [found.entities[i].kind for i in (source, target)]
        sides = _SIDES.get(str(kind), (set(), set()))
        if not named or kinds[0] not in sides[0] or kinds[1] not in sides[1]:
            found.rejected += 1
        elif (source, target, kind) not in seen:
            seen.add((source, target, kind))
            found.relations.append(Relation(source, target, kind, *span))
    _leave_out_ordinary_words(found)
    return found
