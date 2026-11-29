"""Build patched Big-Endian Wii U TLKs, updated WiiUTOC.bin files, and Aroma SDCafiine package."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from typing import Dict, List, Tuple

from extract_strings import METADATA_IDS, is_non_translatable
from tlk_tool import read_tlk, write_tlk
from toc_tool import patch_toc

CONTENT_ROOT = os.path.join("decriptado", "content")
WORK_ROOT = os.path.join("traducao", "work")

PATCH_CONTENT_ROOT = os.path.join(
    "patch",
    "wiiu",
    "sdcafiine",
    "000500001010F500",
    "ME3_PTBR",
    "content",
)

# Each entry: (toc_rel_to_content, toc_content_root_rel, [tlk_rel_to_toc_root, ...])
TARGETS: List[Tuple[str, str, List[str]]] = [
    (
        r"BioGame\WiiUTOC.bin",
        "",
        [r"BioGame\CookedWiiU\BIOGame_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_DH1\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_DH1",
        [r"CookedWiiU\DLC_CON_DH1_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_END\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_END",
        [r"CookedWiiU\DLC_CON_END_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_GUN01\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_GUN01",
        [r"CookedWiiU\DLC_CON_GUN01_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_MP1\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_MP1",
        [r"CookedWiiU\DLC_CON_MP1_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_MP2\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_MP2",
        [r"CookedWiiU\DLC_CON_MP2_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_MP3\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_MP3",
        [r"CookedWiiU\DLC_CON_MP3_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_PRO1\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_PRO1",
        [r"CookedWiiU\DLC_CON_PRO1_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_PRO2\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_PRO2",
        [r"CookedWiiU\DLC_CON_PRO2_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_CON_PRO3\WiiUTOC.bin",
        r"BioGame\DLC\DLC_CON_PRO3",
        [r"CookedWiiU\DLC_CON_PRO3_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_HEN_PR\WiiUTOC.bin",
        r"BioGame\DLC\DLC_HEN_PR",
        [r"CookedWiiU\DLC_HEN_PR_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
    (
        r"BioGame\DLC\DLC_WiiU_TLK\WiiUTOC.bin",
        r"BioGame\DLC\DLC_WiiU_TLK",
        [r"CookedWiiU\DLC_WiiU_TLK_INT.tlk", r"CookedWiiU\DLC_Shared_INT.tlk"],
    ),
]


def load_translation_map() -> Dict[str, str]:
    with open(os.path.join(WORK_ROOT, "unique_strings.json"), "r", encoding="utf-8") as f:
        unique_strings: List[str] = json.load(f)
    with open(os.path.join(WORK_ROOT, "translations_cache.json"), "r", encoding="utf-8") as f:
        cache: Dict[str, str] = json.load(f)

    missing = [i for i in range(len(unique_strings)) if str(i) not in cache]
    if missing:
        raise RuntimeError(
            f"Cannot build patch: {len(missing)} strings in {WORK_ROOT}/unique_strings.json are not translated yet."
        )
    return {unique_strings[i]: cache[str(i)] for i in range(len(unique_strings))}


def main() -> None:
    trans_map = load_translation_map()

    if os.path.exists(PATCH_CONTENT_ROOT):
        shutil.rmtree(PATCH_CONTENT_ROOT)
    os.makedirs(PATCH_CONTENT_ROOT, exist_ok=True)

    # Cache compiled bytes for identical source TLKs (e.g. DLC_Shared_INT.tlk)
    compiled_cache: Dict[str, Tuple[bytes, int, int]] = {}
    total_tlks = 0
    total_tocs = 0

    for toc_rel, toc_root_rel, tlk_rels in TARGETS:
        toc_updates: Dict[str, Tuple[int, bytes]] = {}
        for tlk_rel in tlk_rels:
            rel_from_content = os.path.join(toc_root_rel, tlk_rel) if toc_root_rel else tlk_rel
            src_tlk = os.path.join(CONTENT_ROOT, rel_from_content)
            dst_tlk = os.path.join(PATCH_CONTENT_ROOT, rel_from_content)

            with open(src_tlk, "rb") as f:
                src_sha1 = hashlib.sha1(f.read()).hexdigest()
            orig_size = os.path.getsize(src_tlk)

            if src_sha1 in compiled_cache:
                out_bytes, translated_cnt, total_active = compiled_cache[src_sha1]
                os.makedirs(os.path.dirname(dst_tlk), exist_ok=True)
                with open(dst_tlk, "wb") as f:
                    f.write(out_bytes)
            else:
                orig = read_tlk(src_tlk)
                new_e1 = []
                translated_cnt = 0
                total_active = 0
                for sid, text in orig["entry1"]:
                    if text is None:
                        new_e1.append((sid, None))
                        continue
                    total_active += 1
                    if sid in METADATA_IDS or is_non_translatable(text):
                        new_e1.append((sid, text))
                    else:
                        ptbr = trans_map[text]
                        new_e1.append((sid, ptbr))
                        translated_cnt += 1
                out_bytes = write_tlk(dst_tlk, new_e1, orig["entry2"])
                compiled_cache[src_sha1] = (out_bytes, translated_cnt, total_active)

            new_sha1_bytes = hashlib.sha1(out_bytes).digest()
            toc_updates[tlk_rel] = (len(out_bytes), new_sha1_bytes)
            total_tlks += 1
            print(
                f"TLK: {rel_from_content:58s} | {orig_size:7d} -> {len(out_bytes):7d} bytes "
                f"| translated {translated_cnt:5d}/{total_active:5d}"
            )

        src_toc = os.path.join(CONTENT_ROOT, toc_rel)
        dst_toc = os.path.join(PATCH_CONTENT_ROOT, toc_rel)
        matched = patch_toc(src_toc, dst_toc, toc_updates)
        total_tocs += 1
        print(f"TOC: {toc_rel:58s} | updated {matched} entries")

    print("-" * 95)
    print(f"DONE: Built {total_tlks} patched TLK files and {total_tocs} patched WiiUTOC.bin files.")


if __name__ == "__main__":
    main()
