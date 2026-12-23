from __future__ import annotations

import pytest

from archive_engine.evaluate import Span, mean, score

RIGHT = Span("a", 100, 200)


def passage(start, end, document="a"):
    return Span(document, start, end)


def test_the_right_passage_first():
    result = score([passage(50, 300), passage(300, 500)], [RIGHT], 5)
    assert (result.precision, result.recall, result.reciprocal_rank, result.ndcg) == (0.5, 1, 1, 1)


def test_the_right_passage_later_scores_less():
    others = [passage(300, 500), passage(500, 700)]
    result = score([*others, passage(50, 300)], [RIGHT], 5)
    assert result.recall == 1 and result.reciprocal_rank == pytest.approx(1 / 3)
    assert result.ndcg == pytest.approx(0.5)


def test_only_the_first_k_count():
    assert score([passage(300, 500), passage(0, 300)], [RIGHT], 1).recall == 0


@pytest.mark.parametrize(
    "found, relevant", [((150, 400), True), ((151, 400), False), ((0, 149), False)]
)
def test_half_of_the_quotation_is_enough(found, relevant):
    assert bool(score([passage(*found)], [RIGHT], 5).recall) is relevant


def test_another_document_never_counts():
    assert score([passage(0, 1000, "b")], [RIGHT], 5).recall == 0


def test_two_passages_with_the_same_quotation_do_not_score_twice():
    result = score([passage(0, 300), passage(90, 210)], [RIGHT], 5)
    assert result.precision == 1 and result.recall == 1 and result.ndcg == 1


def test_every_expected_quotation_counts():
    other = Span("b", 0, 50)
    half = score([passage(0, 300), passage(300, 400)], [RIGHT, other], 5)
    assert half.recall == 0.5 and 0 < half.ndcg < 1
    assert score([passage(0, 300), passage(0, 90, "b")], [RIGHT, other], 5).ndcg == 1


def test_nothing_found_and_nothing_expected():
    assert score([], [RIGHT], 5).precision == 0
    with pytest.raises(ValueError):
        score([passage(0, 1)], [], 5)


def test_an_empty_mean_is_not_zero():
    assert mean([None, None]) is None and mean([1, None, 0]) == 0.5
