from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

import pytest
from app.engine import SourceSyntaxError, analyze_batch

FIXTURES = Path(__file__).parent / "fixtures"
LANGUAGES = [
    ("PYTHON", "python", "py"),
    ("JAVA", "java", "java"),
    ("CPP", "cpp", "cpp"),
]


def read(path):
    return (FIXTURES / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("language,directory,ext", LANGUAGES)
def test_labeled_pairs(language, directory, ext):
    names = {1: "original", 2: "identical", 3: "renamed", 4: "different"}
    submissions = {
        key: {f"{name}.{ext}": read(f"{directory}/{name}.{ext}")}
        for key, name in names.items()
    }
    pairs = list(analyze_batch(language, submissions))
    assert [(p.left_id, p.right_id) for p in pairs] == [
        (1, 2),
        (1, 3),
        (1, 4),
        (2, 3),
        (2, 4),
        (3, 4),
    ]
    for pair in pairs:
        if pair.right_id == 4:
            assert pair.score < 50
        else:
            assert pair.score == Decimal("100.00")
            assert pair.matched_intervals
        for match in pair.matched_intervals:
            for student_id, side in [
                (pair.left_id, match.left),
                (pair.right_id, match.right),
            ]:
                assert (
                    1
                    <= side.start_line
                    <= side.end_line
                    <= len(submissions[student_id][side.file].splitlines())
                )


def test_template_exclusion_changes_decision():
    files = {
        1: {"main.py": read("template/average.py")},
        2: {"solution.py": read("template/reverse.py")},
    }
    starter = read("template/starter.py")
    raw = next(analyze_batch("PYTHON", files))
    filtered = next(analyze_batch("PYTHON", files, template_source=starter))
    assert filtered.score < 50 < raw.score
    assert min(m.left.start_line for m in filtered.matched_intervals) > 1


def test_template_only_or_too_short_has_no_evidence():
    starter = read("template/starter.py")
    submissions = {
        7: {"x.py": starter},
        2: {"main.py": starter},
        3: {"pass.py": "pass"},
        4: {"a.py": "# blank"},
    }
    pairs = list(analyze_batch("PYTHON", submissions, template_source=starter))
    assert len(pairs) == 6
    assert all(p.score == Decimal("0.00") and not p.matched_intervals for p in pairs)


def test_distinct_solution_files_survive_template_removal():
    starter = read("template/starter.py")
    submissions = {
        1: {"starter.py": starter, "count.py": read("python/original.py")},
        2: {"given.py": starter, "tally.py": read("python/renamed.py")},
    }
    pair = next(analyze_batch("PYTHON", submissions, template_source=starter))
    assert pair.score == 100
    assert {(m.left.file, m.right.file) for m in pair.matched_intervals} == {
        ("count.py", "tally.py")
    }


def test_expected_jaccard_and_paired_original_line_numbers():
    left = {"a.py": "pass\n...\n42\n"}
    right = {"b.py": "# notes\n\npass\n...\nNone\n"}
    result = next(analyze_batch("PYTHON", {9: right, 2: left}, k=1, w=1))
    assert result.score == Decimal("50.00")
    assert [asdict(m) for m in result.matched_intervals] == [
        {
            "left": {"file": "a.py", "start_line": 1, "end_line": 2},
            "right": {"file": "b.py", "start_line": 3, "end_line": 4},
        }
    ]
    swapped = next(analyze_batch("PYTHON", {9: left, 2: right}, k=1, w=1))
    assert result.score == swapped.score
    assert result.matched_intervals[0].left == swapped.matched_intervals[0].right


def test_multi_file_preserves_header_and_implementation_boundaries():
    files = {
        "lib/tally.h": "int sum(int x);",
        "src/sum.cc": "int sum(int x){return x+1;}",
    }
    identical = next(analyze_batch("CPP", {1: files, 2: dict(reversed(files.items()))}))
    assert identical.score == 100
    assert {m.left.file for m in identical.matched_intervals} == files.keys()
    split = {1: {"a.py": "pass", "b.py": "..."}, 2: {"ab.py": "pass\n..."}}
    assert next(analyze_batch("PYTHON", split, k=2, w=1)).score == 0


def test_repeated_hits_cover_all_occurrences_without_bridging_gaps():
    copies = {"a.py": "pass\n\n\npass\n", "b.py": "pass"}
    one = {"r.py": "# head\npass"}
    result = next(analyze_batch("PYTHON", {1: copies, 2: one}, k=1, w=1))
    assert result.score == 100
    assert [
        (m.left.file, m.left.start_line, m.left.end_line)
        for m in result.matched_intervals
    ] == [("a.py", 1, 1), ("a.py", 4, 4), ("b.py", 1, 1)]
    assert all(
        m.right.start_line == m.right.end_line == 2 for m in result.matched_intervals
    )


def test_profile_once_per_file_and_template(monkeypatch):
    from app.engine import similarity

    calls = []
    tokenize = similarity.tokenize

    def counted(language, source, *, filename):
        calls.append(filename)
        return tokenize(language, source, filename=filename)

    monkeypatch.setattr(similarity, "tokenize", counted)
    pairs = list(
        analyze_batch(
            "PYTHON",
            {i: {f"{i}.py": "n=1"} for i in range(10)},
            template_source="pass",
            k=1,
            w=1,
        )
    )
    assert len(pairs) == 45
    assert len(calls) == len(set(calls)) == 11


@pytest.mark.parametrize(
    "language, files, options",
    [
        ("RUST", {}, {}),
        ("PYTHON", {}, {"k": 0}),
        ("PYTHON", {}, {"w": -1}),
        ("JAVA", {1: {"other.py": "pass"}}, {}),
        ("CPP", {1: {"other.c": "int x;"}}, {}),
    ],
)
def test_invalid_request(language, files, options):
    with pytest.raises(ValueError):
        list(analyze_batch(language, files, **options))


def test_invalid_template_and_empty_batch():
    assert list(analyze_batch("PYTHON", {})) == []
    with pytest.raises(SourceSyntaxError, match="<template>"):
        list(analyze_batch("JAVA", {}, template_source="class Bad {"))
