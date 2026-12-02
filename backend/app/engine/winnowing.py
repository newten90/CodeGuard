"""Hash polinomial 64-bit dan pemilihan minimum paling kanan."""

from collections import deque
from collections.abc import Iterator, Sequence
from functools import lru_cache
from hashlib import blake2b

from .tokenizer import Token

BASE = 1000003
MODULUS = 1 << 64
MASK = MODULUS - 1


@lru_cache(maxsize=2048)
def _symbol(value: str) -> int:
    digest = blake2b(value.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big")


def rolling_hashes(tokens: Sequence[Token], k: int) -> list[int]:
    if k < 1:
        raise ValueError("k harus positif")
    if len(tokens) < k:
        return []
    symbols = [_symbol(token.value) for token in tokens]
    leading_weight = pow(BASE, k - 1, MODULUS)
    current = 0
    for symbol in symbols[:k]:
        current = (current * BASE + symbol) & MASK
    hashes = [current]
    for i in range(k, len(symbols)):
        current = (
            (current - symbols[i - k] * leading_weight) * BASE + symbols[i]
        ) & MASK
        hashes.append(current)
    return hashes


def winnow(hashes: Sequence[int], w: int) -> Iterator[int]:
    """Kembalikan indeks fingerprint; input pendek membentuk satu window."""
    if w < 1:
        raise ValueError("w harus positif")
    width = min(w, len(hashes))
    candidates: deque[int] = deque()
    last = -1
    for index, value in enumerate(hashes):
        if candidates and candidates[0] <= index - width:
            candidates.popleft()
        while candidates and hashes[candidates[-1]] >= value:
            candidates.pop()
        candidates.append(index)
        if index + 1 >= width and candidates[0] != last:
            last = candidates[0]
            yield last
