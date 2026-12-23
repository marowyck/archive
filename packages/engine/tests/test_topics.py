from __future__ import annotations

import numpy as np

from archive_engine.topics import find_topics


def passages():
    """Three subjects, each around its own direction."""
    random = np.random.default_rng(3)
    vectors, words = [], []
    for axis, name in enumerate(["birds", "lamps", "ships"]):
        for i in range(10):
            vector = np.zeros(8)
            vector[axis] = 1
            vector += random.normal(0, 0.05, 8)
            vectors.append(vector / np.linalg.norm(vector))
            words.append([name, "rock", f"detail{axis}{i}"])
    return np.array(vectors), words


def test_subjects_are_found_and_named():
    vectors, words = passages()
    topics = find_topics(vectors, words, most=3)
    assert sorted(topic.words[0] for topic in topics) == ["birds", "lamps", "ships"]
    assert all(len({i // 10 for i in topic.members}) == 1 for topic in topics)
    assert sorted(i for topic in topics for i in topic.members) == list(range(30))


def test_the_same_passages_give_the_same_topics():
    vectors, words = passages()
    assert find_topics(vectors, words) == find_topics(vectors, words)


def test_few_passages_have_no_topics():
    vectors, words = passages()
    assert find_topics(vectors[:4], words[:4]) == []


def test_words_that_appear_once_do_not_name_a_topic():
    vectors, words = passages()
    names = {word for topic in find_topics(vectors, words, most=3) for word in topic.words}
    assert not any(name.startswith("detail") for name in names)
