"""End-to-end verification of all patched TLKs, WiiUTOC.bin files, and SDCafiine layout."""

from __future__ import annotations

import os

from build_patch import CONTENT_ROOT, PATCH_CONTENT_ROOT, TARGETS
from extract_strings import METADATA_IDS, is_non_translatable
from tlk_tool import TLK_MAGIC, TLK_MIN_VERSION, TLK_VERSION, read_tlk
from toc_tool import verify_toc
from token_validator import validate_pair


def main() -> None:
    total_active_checked = 0
    total_translated_checked = 0
    tlk_files_checked = 0
    toc_files_checked = 0

    sample_targets = {
        r"BioGame\CookedWiiU\BIOGame_INT.tlk",
        r"BioGame\DLC\DLC_WiiU_TLK\CookedWiiU\DLC_WiiU_TLK_INT.tlk",
        r"BioGame\DLC\DLC_HEN_PR\CookedWiiU\DLC_HEN_PR_INT.tlk",
        r"BioGame\DLC\DLC_CON_DH1\CookedWiiU\DLC_CON_DH1_INT.tlk",
        r"BioGame\DLC\DLC_CON_END\CookedWiiU\DLC_CON_END_INT.tlk",
    }
    samples = {}

    for toc_rel, toc_root_rel, tlk_rels in TARGETS:
        for tlk_rel in tlk_rels:
            rel_from_content = os.path.join(toc_root_rel, tlk_rel) if toc_root_rel else tlk_rel
            orig_tlk_path = os.path.join(CONTENT_ROOT, rel_from_content)
            patched_tlk_path = os.path.join(PATCH_CONTENT_ROOT, rel_from_content)

            orig = read_tlk(orig_tlk_path)
            patched = read_tlk(patched_tlk_path)

            magic, ver, min_ver, _, _, _, _ = patched["header"]
            assert (magic, ver, min_ver) == (TLK_MAGIC, TLK_VERSION, TLK_MIN_VERSION), rel_from_content
            assert len(patched["entry1"]) == len(orig["entry1"]), f"entry1 count mismatch: {rel_from_content}"
            assert patched["entry2"] == orig["entry2"], f"entry2 mismatch: {rel_from_content}"

            file_samples = []
            for (osid, otxt), (psid, ptxt) in zip(orig["entry1"], patched["entry1"]):
                assert osid == psid, f"ID order mismatch in {rel_from_content}: {osid} vs {psid}"
                if otxt is None:
                    assert ptxt is None, f"Expected None at ID {osid} in {rel_from_content}"
                    continue
                total_active_checked += 1
                if osid in METADATA_IDS or is_non_translatable(otxt):
                    assert ptxt == otxt, f"Non-translatable/metadata ID {osid} changed in {rel_from_content}"
                else:
                    ok, reason = validate_pair(otxt, ptxt)
                    assert ok, f"Validation failed in {rel_from_content} ID {osid}: {reason}"
                    total_translated_checked += 1
                    if rel_from_content in sample_targets and len(file_samples) < 3 and len(otxt) > 25:
                        file_samples.append((osid, otxt, ptxt))

            if file_samples:
                samples[rel_from_content] = file_samples
            tlk_files_checked += 1

        orig_toc = os.path.join(CONTENT_ROOT, toc_rel)
        patched_toc = os.path.join(PATCH_CONTENT_ROOT, toc_rel)
        toc_disk_root = os.path.join(PATCH_CONTENT_ROOT, toc_root_rel) if toc_root_rel else PATCH_CONTENT_ROOT
        mod_cnt, unmod_cnt = verify_toc(patched_toc, toc_disk_root, orig_toc, set(tlk_rels))
        print(f"TOC OK {toc_rel:45s} (modified={mod_cnt}, unmodified={unmod_cnt})")
        toc_files_checked += 1

    # Verify exact file count inside PATCH_CONTENT_ROOT
    all_files = []
    for root, _, files in os.walk(PATCH_CONTENT_ROOT):
        for fn in files:
            all_files.append(os.path.join(root, fn))
    expected_total = tlk_files_checked + toc_files_checked
    assert len(all_files) == expected_total, f"Unexpected file count: {len(all_files)} vs {expected_total}"

    print("\n=== QA SAMPLES ===")
    for rel, items in samples.items():
        print(f"[{rel}]")
        for sid, otxt, ptxt in items:
            print(f"  ID {sid}:")
            print(f"    EN: {otxt[:140]!r}")
            print(f"    PT: {ptxt[:140]!r}")

    print("\n=== SUMMARY ===")
    print(f"TLK files verified: {tlk_files_checked}")
    print(f"TOC files verified: {toc_files_checked}")
    print(f"Total patch files:  {len(all_files)}")
    print(f"Active entries:     {total_active_checked}")
    print(f"Translated entries: {total_translated_checked}")
    print("ALL PATCH VERIFICATIONS PASSED OK")


if __name__ == "__main__":
    main()
