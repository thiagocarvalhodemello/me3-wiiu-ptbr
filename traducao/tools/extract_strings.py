"""Extract unique translatable strings from shipping Wii U _INT.tlk files and pack batches."""

from __future__ import annotations

import json
import os
import re
from typing import List, Set

from tlk_tool import UNIQUE_SHIPPING_TLK_PATHS, read_tlk

METADATA_IDS = {134217729, 134217730, 134217731}

_ASCII_LETTER_RE = re.compile(r"[A-Za-z]")
_UPPER_BRACE_RE = re.compile(r"^\{[A-Z0-9_:]+\}$")
_ONLY_TOKENS_RE = re.compile(
    r"^(?:<[^>]+>|\[[^\]]+\]|\$\d+|%[0-9.\-+]*[a-zA-Z%]|[\s\W_])+$"
)


def is_non_translatable(s: str) -> bool:
    """Return True if string is empty, numeric, or purely engine tokens/punctuation."""
    st = s.strip()
    if not st:
        return True
    if not _ASCII_LETTER_RE.search(st):
        return True
    if _UPPER_BRACE_RE.fullmatch(st):
        return True
    if _ONLY_TOKENS_RE.fullmatch(st):
        return True
    return False


def main() -> None:
    os.makedirs(r"traducao\work", exist_ok=True)

    # Order DLCs + Wii U exclusive strings first, then BIOGame_INT.tlk
    ordered_paths = [p for p in UNIQUE_SHIPPING_TLK_PATHS if "BIOGame_INT.tlk" not in p] + [
        p for p in UNIQUE_SHIPPING_TLK_PATHS if "BIOGame_INT.tlk" in p
    ]

    seen: Set[str] = set()
    unique_strings: List[str] = []

    for path in ordered_paths:
        tlk = read_tlk(path)
        for sid, text in tlk["entry1"]:
            if text is None or sid in METADATA_IDS:
                continue
            if is_non_translatable(text):
                continue
            if text not in seen:
                seen.add(text)
                unique_strings.append(text)

    char_budget = 9500
    max_items = 140
    batches: List[List[int]] = []
    cur_batch: List[int] = []
    cur_chars = 0

    for idx, s in enumerate(unique_strings):
        slen = len(s)
        if cur_batch and (cur_chars + slen > char_budget or len(cur_batch) >= max_items):
            batches.append(cur_batch)
            cur_batch = []
            cur_chars = 0
        cur_batch.append(idx)
        cur_chars += slen

    if cur_batch:
        batches.append(cur_batch)

    with open(r"traducao\work\unique_strings.json", "w", encoding="utf-8") as f:
        json.dump(unique_strings, f, ensure_ascii=False, indent=2)

    with open(r"traducao\work\batches.json", "w", encoding="utf-8") as f:
        json.dump(batches, f)

    cache_path = r"traducao\work\translations_cache.json"
    if not os.path.exists(cache_path):
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump({}, f)

    total_chars = sum(len(s) for s in unique_strings)
    print(f"Extracted {len(unique_strings)} unique translatable strings ({total_chars:,} chars)")
    print(f"Packed into {len(batches)} batches (max {max_items} strings / {char_budget} chars per batch)")


if __name__ == "__main__":
    main()
