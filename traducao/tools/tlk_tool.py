"""Big-Endian Mass Effect 3 Wii U TLK reader, writer, and round-trip verifier."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import heapq
import os
import struct
import tempfile
from typing import Dict, List, Optional, Tuple

TLK_MAGIC = 0x006B6C54
TLK_VERSION = 3
TLK_MIN_VERSION = 2

SHIPPING_TLK_PATHS = [
    r"decriptado\content\BioGame\CookedWiiU\BIOGame_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_DH1\CookedWiiU\DLC_CON_DH1_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_DH1\CookedWiiU\DLC_Shared_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_END\CookedWiiU\DLC_CON_END_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_GUN01\CookedWiiU\DLC_CON_GUN01_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_MP1\CookedWiiU\DLC_CON_MP1_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_MP2\CookedWiiU\DLC_CON_MP2_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_MP3\CookedWiiU\DLC_CON_MP3_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_PRO1\CookedWiiU\DLC_CON_PRO1_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_PRO2\CookedWiiU\DLC_CON_PRO2_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_PRO3\CookedWiiU\DLC_CON_PRO3_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_HEN_PR\CookedWiiU\DLC_HEN_PR_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_WiiU_TLK\CookedWiiU\DLC_WiiU_TLK_INT.tlk",
]
# Note: DLC_Shared_INT.tlk is identical across 8 DLCs; we also keep the 12 unique paths.
UNIQUE_SHIPPING_TLK_PATHS = [
    r"decriptado\content\BioGame\CookedWiiU\BIOGame_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_DH1\CookedWiiU\DLC_CON_DH1_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_DH1\CookedWiiU\DLC_Shared_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_END\CookedWiiU\DLC_CON_END_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_GUN01\CookedWiiU\DLC_CON_GUN01_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_MP1\CookedWiiU\DLC_CON_MP1_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_MP2\CookedWiiU\DLC_CON_MP2_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_MP3\CookedWiiU\DLC_CON_MP3_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_PRO1\CookedWiiU\DLC_CON_PRO1_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_PRO2\CookedWiiU\DLC_CON_PRO2_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_CON_PRO3\CookedWiiU\DLC_CON_PRO3_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_HEN_PR\CookedWiiU\DLC_HEN_PR_INT.tlk",
    r"decriptado\content\BioGame\DLC\DLC_WiiU_TLK\CookedWiiU\DLC_WiiU_TLK_INT.tlk",
]


def read_tlk(path: str) -> dict:
    """Decode a Big-Endian Wii U TLK file into header and entry1/entry2 string lists."""
    with open(path, "rb") as f:
        buf = f.read()

    magic, ver, min_ver, e1_cnt, e2_cnt, tree_cnt, data_len = struct.unpack(">7I", buf[:28])
    if magic != TLK_MAGIC:
        raise ValueError(f"Invalid TLK magic {magic:#x} in {path}")
    if ver != TLK_VERSION or min_ver != TLK_MIN_VERSION:
        raise ValueError(f"Unexpected TLK version ({ver}, {min_ver}) in {path}")

    pos = 28
    e1_raw = [struct.unpack_from(">ii", buf, pos + i * 8) for i in range(e1_cnt)]
    pos += e1_cnt * 8
    e2_raw = [struct.unpack_from(">ii", buf, pos + i * 8) for i in range(e2_cnt)]
    pos += e2_cnt * 8
    tree = [struct.unpack_from(">ii", buf, pos + i * 8) for i in range(tree_cnt)]
    pos += tree_cnt * 8
    data = buf[pos : pos + data_len]
    if len(data) != data_len:
        raise ValueError(f"Truncated TLK bitstream in {path}: expected {data_len}, got {len(data)}")

    cache: Dict[int, Optional[str]] = {-1: None}

    def decode_str(bit_off: int) -> Optional[str]:
        if bit_off < 0:
            return None
        cached = cache.get(bit_off)
        if cached is not None:
            return cached
        start_off = bit_off
        chars: List[str] = []
        idx = 0
        while True:
            bit = (data[bit_off >> 3] >> (bit_off & 7)) & 1
            bit_off += 1
            nxt = tree[idx][bit]
            if nxt < 0:
                ch = (-1 - nxt) & 0xFFFF
                if ch == 0:
                    break
                chars.append(chr(ch))
                idx = 0
            else:
                idx = nxt
        res = "".join(chars)
        cache[start_off] = res
        return res

    entry1 = [(sid, decode_str(off)) for sid, off in e1_raw]
    entry2 = [(sid, decode_str(off)) for sid, off in e2_raw]
    return {
        "header": (magic, ver, min_ver, e1_cnt, e2_cnt, tree_cnt, data_len),
        "entry1": entry1,
        "entry2": entry2,
    }


class _HuffNode:
    """Internal or leaf Huffman tree node."""

    __slots__ = ("freq", "char_code", "left", "right")

    def __init__(
        self,
        freq: int,
        char_code: Optional[int] = None,
        left: Optional["_HuffNode"] = None,
        right: Optional["_HuffNode"] = None,
    ) -> None:
        self.freq = freq
        self.char_code = char_code
        self.left = left
        self.right = right


def _build_huffman_tree(freq: Counter) -> Tuple[List[Tuple[int, int]], Dict[int, List[int]]]:
    """Build a Huffman tree with root at index 0 and return (tree_nodes, code_bits_by_char)."""
    if not freq:
        freq[0] = 1

    heap = []
    uid = 0
    for ch_code, count in sorted(freq.items()):
        heapq.heappush(heap, (count, uid, _HuffNode(count, char_code=ch_code)))
        uid += 1

    if len(heap) == 1:
        _, _, only = heapq.heappop(heap)
        root = _HuffNode(only.freq, left=only, right=only)
    else:
        while len(heap) > 1:
            f1, _, n1 = heapq.heappop(heap)
            f2, _, n2 = heapq.heappop(heap)
            heapq.heappush(heap, (f1 + f2, uid, _HuffNode(f1 + f2, left=n1, right=n2)))
            uid += 1
        _, _, root = heapq.heappop(heap)

    if root.char_code is not None:
        root = _HuffNode(root.freq, left=root, right=root)

    # Assign contiguous indices starting with root at index 0 via BFS.
    internal_nodes: List[_HuffNode] = [root]
    node_to_idx: Dict[int, int] = {id(root): 0}
    head = 0
    while head < len(internal_nodes):
        cur = internal_nodes[head]
        head += 1
        for child in (cur.left, cur.right):
            assert child is not None
            if child.char_code is None and id(child) not in node_to_idx:
                node_to_idx[id(child)] = len(internal_nodes)
                internal_nodes.append(child)

    def encode_child(child: _HuffNode) -> int:
        if child.char_code is not None:
            return -(child.char_code + 1)
        return node_to_idx[id(child)]

    tree_table = [(encode_child(n.left), encode_child(n.right)) for n in internal_nodes]

    codes: Dict[int, List[int]] = {}

    def walk(node: _HuffNode, path: List[int]) -> None:
        if node.char_code is not None:
            codes[node.char_code] = list(path)
            return
        assert node.left is not None and node.right is not None
        path.append(0)
        walk(node.left, path)
        path.pop()
        path.append(1)
        walk(node.right, path)
        path.pop()

    walk(root, [])
    return tree_table, codes


def write_tlk(
    path: str,
    entry1: List[Tuple[int, Optional[str]]],
    entry2: List[Tuple[int, Optional[str]]],
) -> bytes:
    """Encode entry1 and entry2 into a Big-Endian Wii U TLK file and return raw bytes."""
    unique_counts: Counter = Counter()
    for _, text in entry1:
        if text is not None:
            unique_counts[text] += 1
    for _, text in entry2:
        if text is not None:
            unique_counts[text] += 1

    char_freq: Counter = Counter()
    for text, mult in unique_counts.items():
        for ch in text:
            code = ord(ch)
            if code == 0 or code > 0xFFFF:
                raise ValueError(f"Unsupported non-BMP or NUL character U+{code:04X} in string: {text[:80]!r}")
            char_freq[code] += mult
        char_freq[0] += mult

    tree_table, codes = _build_huffman_tree(char_freq)

    data = bytearray()
    bit_pos = 0
    str_to_offset: Dict[str, int] = {}

    def append_bit(b: int) -> None:
        nonlocal bit_pos
        byte_idx = bit_pos >> 3
        if byte_idx >= len(data):
            data.append(0)
        if b:
            data[byte_idx] |= 1 << (bit_pos & 7)
        bit_pos += 1

    for text in unique_counts:
        str_to_offset[text] = bit_pos
        for ch in text:
            for b in codes[ord(ch)]:
                append_bit(b)
        for b in codes[0]:
            append_bit(b)

    e1_cnt = len(entry1)
    e2_cnt = len(entry2)
    tree_cnt = len(tree_table)
    data_len = len(data)

    out = bytearray(28 + (e1_cnt + e2_cnt + tree_cnt) * 8 + data_len)
    struct.pack_into(">7I", out, 0, TLK_MAGIC, TLK_VERSION, TLK_MIN_VERSION, e1_cnt, e2_cnt, tree_cnt, data_len)

    pos = 28
    for sid, text in entry1:
        off = -1 if text is None else str_to_offset[text]
        struct.pack_into(">ii", out, pos, sid, off)
        pos += 8
    for sid, text in entry2:
        off = -1 if text is None else str_to_offset[text]
        struct.pack_into(">ii", out, pos, sid, off)
        pos += 8
    for left, right in tree_table:
        struct.pack_into(">ii", out, pos, left, right)
        pos += 8
    out[pos:] = data

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(out)
    return bytes(out)


def verify_roundtrip(paths: List[str]) -> None:
    """Verify read -> write -> read produces 100% identical entries for every TLK."""
    with tempfile.TemporaryDirectory() as tmpdir:
        for i, p in enumerate(paths):
            orig = read_tlk(p)
            tmp_out = os.path.join(tmpdir, f"rt_{i}.tlk")
            write_tlk(tmp_out, orig["entry1"], orig["entry2"])
            rt = read_tlk(tmp_out)
            if rt["entry1"] != orig["entry1"]:
                raise AssertionError(f"entry1 mismatch after round-trip on {p}")
            if rt["entry2"] != orig["entry2"]:
                raise AssertionError(f"entry2 mismatch after round-trip on {p}")
            print(
                f"OK {p} (e1={len(orig['entry1'])}, e2={len(orig['entry2'])}, "
                f"orig_bytes={os.path.getsize(p)}, rt_bytes={os.path.getsize(tmp_out)})"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Wii U ME3 Big-Endian TLK tool")
    parser.add_argument("--verify-roundtrip", action="store_true", help="Verify round-trip encoding on all shipping TLKs")
    args = parser.parse_args()
    if args.verify_roundtrip:
        seen = set()
        unique_paths = []
        for p in UNIQUE_SHIPPING_TLK_PATHS:
            h = hashlib.sha1(open(p, "rb").read()).hexdigest()
            if h not in seen:
                seen.add(h)
                unique_paths.append(p)
        assert len(unique_paths) == 13 or len(unique_paths) == 12, f"Unexpected count {len(unique_paths)}"
        verify_roundtrip(unique_paths)
        print(f"ALL {len(unique_paths)} TLKs ROUND-TRIP VERIFIED OK")


if __name__ == "__main__":
    main()
