"""Perbandingan per batch dengan fingerprint per file dan bukti lokasi berpasangan."""

from collections import defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations

from .tokenizer import GRAMMARS, check_extension, tokenize
from .winnowing import rolling_hashes, winnow


@dataclass(frozen=True, order=True, slots=True)
class LineRange:
    file: str
    start_line: int
    end_line: int


@dataclass(frozen=True, order=True, slots=True)
class Match:
    left: LineRange
    right: LineRange


@dataclass(frozen=True, slots=True)
class PairResult:
    left_id: int
    right_id: int
    score: Decimal
    matched_intervals: tuple[Match, ...]


Profile = dict[int, list[LineRange]]


def _fingerprints(language: str, source: str, path: str, k: int, w: int):
    tokens = tokenize(language, source, filename=path)
    hashes = rolling_hashes(tokens, k)
    for index in winnow(hashes, w):
        yield (
            hashes[index],
            LineRange(path, tokens[index].start_line, tokens[index + k - 1].end_line),
        )


def _profile(
    language: str, files: Mapping[str, str], k: int, w: int, excluded: set[int]
) -> Profile:
    profile = defaultdict(list)
    for path in sorted(files):
        check_extension(language, path)
        for digest, location in _fingerprints(language, files[path], path, k, w):
            if digest not in excluded:
                places = profile[digest]
                if not places or places[-1] != location:
                    places.append(location)
    return dict(profile)


def _merge_matches(matches: set[Match]) -> tuple[Match, ...]:
    merged: list[Match] = []
    for match in sorted(
        matches, key=lambda m: (m.left.file, m.right.file, m.left, m.right)
    ):
        if merged:
            prev = merged[-1]
            if (
                prev.left.file == match.left.file
                and prev.right.file == match.right.file
                and match.left.start_line <= prev.left.end_line + 1
                and prev.right.start_line
                <= match.right.start_line
                <= prev.right.end_line + 1
            ):
                merged[-1] = Match(
                    LineRange(
                        prev.left.file,
                        prev.left.start_line,
                        max(prev.left.end_line, match.left.end_line),
                    ),
                    LineRange(
                        prev.right.file,
                        prev.right.start_line,
                        max(prev.right.end_line, match.right.end_line),
                    ),
                )
                continue
        merged.append(match)
    return tuple(merged)


def _compare(left_id: int, right_id: int, left: Profile, right: Profile) -> PairResult:
    common = left.keys() & right.keys()
    union_size = len(left) + len(right) - len(common)
    ratio = Decimal(100 * len(common)) / union_size if union_size else Decimal(0)
    score = ratio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    matches: set[Match] = set()
    for digest in common:
        a, b = left[digest], right[digest]
        # Align occurrences in source order. Reuse the last counterpart for
        # surplus occurrences so both sides are covered without a cross product.
        for i in range(max(len(a), len(b))):
            matches.add(Match(a[min(i, len(a) - 1)], b[min(i, len(b) - 1)]))
    return PairResult(left_id, right_id, score, _merge_matches(matches))


def analyze_batch(
    language: str,
    submissions: Mapping[int, Mapping[str, str]],
    *,
    template_source: str | None = None,
    k: int = 5,
    w: int = 4,
) -> Iterator[PairResult]:
    """Hitung profil sekali dan hasilkan setiap pasangan ID dalam urutan kanonis."""
    if language not in GRAMMARS:
        raise ValueError(f"Bahasa tidak didukung: {language}")
    if k < 1 or w < 1:
        raise ValueError("k dan w harus positif")
    excluded = set()
    if template_source:
        excluded = {
            digest
            for digest, _ in _fingerprints(
                language, template_source, "<template>", k, w
            )
        }
    profiles = {
        key: _profile(language, submissions[key], k, w, excluded)
        for key in sorted(submissions)
    }
    for a, b in combinations(profiles, 2):
        yield _compare(a, b, profiles[a], profiles[b])
