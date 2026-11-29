"""Token extraction, pt-BR text sanitization, and validation helpers for ME3 TLKs."""

from __future__ import annotations

from collections import Counter
import re
from typing import List, Tuple

_ANGLE_RE = re.compile(r"<[^>]+>")
_SQUARE_RE = re.compile(r"\[[A-Za-z0-9_]+\]")
_DOLLAR_RE = re.compile(r"\$\d+")
_PERCENT_RE = re.compile(r"%[0-9.\-+]*[a-zA-Z%]")
_BRACE_RE = re.compile(r"\{[^}]+\}")


def _is_immutable_brace(tok: str) -> bool:
    if " " in tok:
        return False
    if "%" in tok or "::" in tok or "INTERRUPT" in tok or "_" in tok:
        return True
    return sum(1 for c in tok if c.isupper()) >= 2


def extract_immutable_tokens(s: str) -> List[str]:
    """Return all immutable engine tokens present in string s."""
    tokens: List[str] = []
    tokens.extend(_ANGLE_RE.findall(s))
    tokens.extend(_SQUARE_RE.findall(s))
    tokens.extend(_DOLLAR_RE.findall(s))
    tokens.extend(_PERCENT_RE.findall(s))
    for b in _BRACE_RE.findall(s):
        if _is_immutable_brace(b):
            tokens.append(b)
    return tokens


def sanitize_ptbr(s: str) -> str:
    """Normalize punctuation and strip unsupported NUL / non-BMP characters."""
    s = (
        s.replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u2026", "...")
        .replace("\u00a0", " ")
        .replace("\u200b", "")
        .replace("\ufeff", "")
    )
    return "".join(c for c in s if 0 < ord(c) <= 0xFFFF)


def validate_pair(src: str, dst: str) -> Tuple[bool, str]:
    """Verify dst is non-empty, BMP-safe, and preserves all immutable tokens of src."""
    if not isinstance(dst, str) or not dst.strip():
        return False, "empty_translation"
    if any(ord(c) == 0 or ord(c) > 0xFFFF for c in dst):
        return False, "non_bmp_or_nul"
    src_toks = Counter(extract_immutable_tokens(src))
    dst_toks = Counter(extract_immutable_tokens(dst))
    if src_toks != dst_toks:
        return False, f"token_mismatch: expected={dict(src_toks)} got={dict(dst_toks)}"
    return True, "ok"
