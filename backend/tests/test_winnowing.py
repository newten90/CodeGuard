from itertools import product
from random import Random

import pytest
from app.engine.tokenizer import tokenize
from app.engine.winnowing import rolling_hashes, winnow


def test_rolling_hash_matches_full_recomputation():
    tokens = tokenize("PYTHON", "def transform(a,b):\n return (a*b + a) / b\n")
    for k in range(1, len(tokens) + 2):
        expected = [
            rolling_hashes(tokens[i : i + k], k)[0] for i in range(len(tokens) - k + 1)
        ]
        assert rolling_hashes(tokens, k) == expected


def test_rightmost_ties_and_same_minimum_in_adjacent_windows():
    assert list(winnow([6, 2, 2, 5, 7, 1], 3)) == [2, 5]
    assert list(winnow([3, 3, 3, 3], 2)) == [1, 2, 3]
    assert list(winnow([5, 2, 2], 20)) == [2]
    assert list(winnow([], 4)) == []


def test_winnowing_matches_naive_reference():
    rng = Random(19)
    for length, width in product(range(1, 32), range(1, 9)):
        hashes = [rng.randrange(7) for _ in range(length)]
        expected = []
        size = min(width, length)
        for start in range(length - size + 1):
            pos = min(range(start, start + size), key=lambda i: (hashes[i], -i))
            if not expected or pos != expected[-1]:
                expected.append(pos)
        assert list(winnow(hashes, width)) == expected


def test_invalid_parameters():
    with pytest.raises(ValueError):
        rolling_hashes([], 0)
    with pytest.raises(ValueError):
        list(winnow([], 0))
