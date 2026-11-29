"""Big-Endian Mass Effect 3 WiiUTOC.bin parser, in-place updater, and verifier."""

from __future__ import annotations

import hashlib
import os
import struct
from typing import Dict, Iterator, Set, Tuple

TOC_MAGIC = 0x3AB70C13
TOC_VERSION = 1


def normalize_toc_path(p: str) -> str:
    """Normalize a TOC path to lowercase with Windows backslashes."""
    return p.replace("/", "\\").lower()


def parse_toc(toc_bytes: bytes) -> Iterator[Tuple[int, int, int, int, bytes, int, str]]:
    """Yield (pos, entry_size, flags, filesize, sha1_bytes, extra, name) for every record."""
    magic, ver, num_buckets = struct.unpack_from(">3I", toc_bytes, 0)
    if magic != TOC_MAGIC or ver != TOC_VERSION:
        raise ValueError(f"Unexpected WiiUTOC header: magic={magic:#x}, ver={ver}")

    for b in range(num_buckets):
        bucket_base = 12 + b * 8
        rel_off, count = struct.unpack_from(">2I", toc_bytes, bucket_base)
        if count == 0:
            continue
        pos = bucket_base + rel_off
        for _ in range(count):
            entry_size, flags, filesize = struct.unpack_from(">HHI", toc_bytes, pos)
            sha1_bytes = toc_bytes[pos + 8 : pos + 28]
            extra = struct.unpack_from(">I", toc_bytes, pos + 28)[0]
            if entry_size == 0:
                end_nul = toc_bytes.index(b"\x00", pos + 32)
                name = toc_bytes[pos + 32 : end_nul].decode("ascii")
            else:
                name = toc_bytes[pos + 32 : pos + entry_size].split(b"\x00", 1)[0].decode("ascii")
            yield (pos, entry_size, flags, filesize, sha1_bytes, extra, name)
            if entry_size == 0:
                break
            pos += entry_size


def patch_toc(
    src_toc_path: str,
    dst_toc_path: str,
    updates_by_lower_path: Dict[str, Tuple[int, bytes]],
) -> int:
    """Patch filesize and SHA-1 in-place for matching paths and write dst_toc_path."""
    with open(src_toc_path, "rb") as f:
        buf = bytearray(f.read())

    norm_updates = {normalize_toc_path(k): v for k, v in updates_by_lower_path.items()}
    matched: Set[str] = set()

    for pos, _esz, _flags, _fsz, _sha1, _extra, name in parse_toc(bytes(buf)):
        key = normalize_toc_path(name)
        if key in norm_updates:
            new_size, new_sha1 = norm_updates[key]
            if len(new_sha1) != 20:
                raise ValueError(f"Expected 20-byte SHA-1 for {name}, got {len(new_sha1)}")
            struct.pack_into(">I", buf, pos + 4, new_size)
            buf[pos + 8 : pos + 28] = new_sha1
            matched.add(key)

    missing = set(norm_updates.keys()) - matched
    if missing:
        raise KeyError(f"Entries not found in {src_toc_path}: {sorted(missing)}")

    os.makedirs(os.path.dirname(os.path.abspath(dst_toc_path)), exist_ok=True)
    with open(dst_toc_path, "wb") as f:
        f.write(buf)
    return len(matched)


def verify_toc(
    toc_path: str,
    content_root: str,
    orig_toc_path: str,
    modified_rel_paths: Set[str],
) -> Tuple[int, int]:
    """Verify modified entries match disk size+SHA1 and unmodified entries match orig_toc_path."""
    with open(toc_path, "rb") as f:
        patched_bytes = f.read()
    with open(orig_toc_path, "rb") as f:
        orig_bytes = f.read()

    norm_modified = {normalize_toc_path(p) for p in modified_rel_paths}
    orig_records = {
        normalize_toc_path(name): (pos, esz, flags, fsz, sha1, extra)
        for pos, esz, flags, fsz, sha1, extra, name in parse_toc(orig_bytes)
    }
    patched_records = list(parse_toc(patched_bytes))
    if len(patched_records) != len(orig_records):
        raise AssertionError(f"Record count mismatch in {toc_path}: {len(patched_records)} vs {len(orig_records)}")

    mod_checked = 0
    unmod_checked = 0
    for pos, esz, flags, fsz, sha1, extra, name in patched_records:
        key = normalize_toc_path(name)
        orig_rec = orig_records.get(key)
        if orig_rec is None:
            raise AssertionError(f"Unexpected entry {name} in {toc_path}")
        if key in norm_modified:
            disk_path = os.path.join(content_root, name.replace("\\", os.sep))
            with open(disk_path, "rb") as df:
                disk_data = df.read()
            if len(disk_data) != fsz:
                raise AssertionError(f"Size mismatch for {name}: TOC={fsz}, disk={len(disk_data)}")
            disk_sha1 = hashlib.sha1(disk_data).digest()
            if disk_sha1 != sha1:
                raise AssertionError(f"SHA-1 mismatch for {name}: TOC={sha1.hex()}, disk={disk_sha1.hex()}")
            if (pos, esz, flags, extra) != (orig_rec[0], orig_rec[1], orig_rec[2], orig_rec[5]):
                raise AssertionError(f"Record metadata altered for {name}")
            mod_checked += 1
        else:
            if (pos, esz, flags, fsz, sha1, extra) != orig_rec:
                raise AssertionError(f"Unmodified entry {name} changed in {toc_path}")
            unmod_checked += 1

    if mod_checked != len(norm_modified):
        raise AssertionError(f"Expected {len(norm_modified)} modified entries in {toc_path}, checked {mod_checked}")
    return mod_checked, unmod_checked
