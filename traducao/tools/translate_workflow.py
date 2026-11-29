"""Dynamic workflow script to translate all ME3 Wii U unique strings to pt-BR."""

import asyncio
import json
import os
import sys
import time

ROOT = WORKSPACES[0]
sys.path.insert(0, os.path.join(ROOT, "traducao", "tools"))

from token_validator import extract_immutable_tokens, sanitize_ptbr, validate_pair  # noqa: E402

UNIQUE_PATH = os.path.join(ROOT, "traducao", "work", "unique_strings.json")
BATCHES_PATH = os.path.join(ROOT, "traducao", "work", "batches.json")
CACHE_PATH = os.path.join(ROOT, "traducao", "work", "translations_cache.json")

SCHEMA = {
    "type": "object",
    "properties": {
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "i": {"type": "integer"},
                    "t": {"type": "string"},
                },
                "required": ["i", "t"],
            },
        }
    },
    "required": ["translations"],
}

GLOSSARY_AND_RULES = """You are a professional Brazilian Portuguese (pt-BR) video game localizer working on *Mass Effect 3: Special Edition* (Nintendo Wii U).
Do NOT call any file, search, or shell tools. Immediately translate every item in the JSON array and call `finish` with `{"translations": [{"i": <int>, "t": "<pt-BR>"}]}`.

MANDATORY GLOSSARY (keep exact terms):
- Shepard -> Shepard
- Commander -> Comandante
- Reapers / Reaper -> Ceifadores / Ceifador
- Mass Relay -> Relé de Massa
- Citadel -> Cidadela
- Normandy -> Normandy
- Spectre -> Espectro
- Systems Alliance / Alliance -> Aliança dos Sistemas / Aliança
- Cerberus -> Cerberus
- Illusive Man -> Homem Ilusório
- Crucible -> Crisol
- Catalyst -> Catalisador
- Council -> Conselho
- Biotics / Biotic -> Bióticos / Biótico
- Omni-tool -> Omniferramenta
- Squadmate -> Companheiro de esquadrão
- Power Wheel -> Roda de Poderes
- Paragon / Renegade -> Exemplar / Renegado
- Medi-gel -> Medi-gel
- Prothean -> Proteano
- Collectors -> Coletores
- Krogan / Turian / Asari / Salarian / Quarian / Geth / Batarian / Volus / Elcor / Hanar / Drell / Vorcha -> Krogan / Turiano / Asari / Salariano / Quarian (Quariano) / Geth / Batarian / Volus / Elcor / Hanar / Drell / Vorcha
- GamePad / Touch Screen -> GamePad / Tela Tátil
- War Assets / Galactic Readiness -> Recursos de Guerra / Prontidão Galáctica
- N7 -> N7

STRICT RULES:
1. Translate naturally into idiomatic Brazilian Portuguese (pt-BR), matching the military sci-fi tone (dialogue, UI, codex, tutorials).
2. Because English uses one shared line for Male and Female Shepard, prefer natural/neutral phrasing when addressing Shepard (e.g., "Comandante", "você") rather than assuming gender unless the English text explicitly indicates gender.
3. NEVER translate, alter, add, or drop any technical token: <CUSTOM0>, <font ...>, </font>, <br>, <BR>, <image>, <sp>, <tab>, [XBoxB_Btn_...], $123456, %s, %f, %p, %b, %m, %%, {ArmorDamage%p}, {ComboDamage}, {INTERRUPT}, {::FAILING::}, or newline escapes (\\n).
4. Plain lowercase/stage cues like {Grunts}, {Sighs}, {Laughs} may be translated (e.g., {Grunhidos}, {Suspira}, {Ri}), EXCEPT {INTERRUPT} or CamelCase/variable tokens which must remain verbatim.
5. Return EVERY index `i` from the input list with a non-empty `t` string."""


def load_cache() -> dict:
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache_atomic(cache: dict) -> None:
    tmp_path = CACHE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    os.replace(tmp_path, CACHE_PATH)


def build_prompt(batch_indices, unique_strings, repair_notes=None, label="Batch"):
    payload = []
    for idx in batch_indices:
        entry = {"i": idx, "s": unique_strings[idx]}
        if repair_notes and idx in repair_notes:
            toks = extract_immutable_tokens(unique_strings[idx])
            entry["required_tokens"] = toks
            entry["prev_error"] = repair_notes[idx]
        payload.append(entry)
    items_json = json.dumps(payload, ensure_ascii=False)
    return (
        f"{label}: translate {len(batch_indices)} strings to pt-BR\n\n"
        f"{GLOSSARY_AND_RULES}\n\n"
        f"INPUT JSON:\n{items_json}"
    )


_QUOTA_MARKERS = (
    "resourceexhausted",
    "429",
    "quota",
    "rate limit",
    "too many requests",
)


def is_quota_error(err_msg: str) -> bool:
    low = err_msg.lower()
    return any(m in low for m in _QUOTA_MARKERS)


def pack_batches(indices, unique_strings, char_budget: int, max_items: int):
    batches = []
    cur = []
    cur_chars = 0
    for idx in indices:
        slen = len(unique_strings[idx])
        if cur and (cur_chars + slen > char_budget or len(cur) >= max_items):
            batches.append(cur)
            cur = []
            cur_chars = 0
        cur.append(idx)
        cur_chars += slen
    if cur:
        batches.append(cur)
    return batches


async def run_wave(wave_batches, unique_strings, cache, repair_notes=None, prefix="Batch"):
    async def safe_worker(item):
        b_num, batch = item
        prompt = build_prompt(
            batch,
            unique_strings,
            repair_notes=repair_notes,
            label=f"{prefix} {b_num}",
        )
        try:
            res = await agent(
                prompt=prompt,
                schema=SCHEMA,
                role=f"{prefix} {b_num} ({len(batch)} str)",
                type_name="self",
                workspace="inherit",
                model="flash",
            )
            return {"ok": True, "b_num": b_num, "batch": batch, "res": res}
        except Exception as exc:
            return {"ok": False, "b_num": b_num, "batch": batch, "error": str(exc)}

    results = await parallel(wave_batches, safe_worker)
    added = 0
    invalid = {}
    failed_batches = 0
    quota_retry = []

    for item in results:
        b_num = item["b_num"]
        batch = item["batch"]
        if not item["ok"]:
            failed_batches += 1
            err_str = item["error"]
            still_missing = [idx for idx in batch if str(idx) not in cache]
            for idx in still_missing:
                invalid[idx] = f"agent_error: {err_str[:120]}"
            if still_missing and is_quota_error(err_str):
                quota_retry.append((b_num, still_missing))
            continue

        batch_set = set(batch)
        returned = {}
        for rec in item["res"].get("translations", []):
            idx = rec.get("i")
            if idx in batch_set and idx not in returned:
                returned[idx] = rec.get("t", "")

        for idx in batch:
            key = str(idx)
            if key in cache:
                continue
            if idx not in returned:
                invalid[idx] = "missing_from_response"
                continue
            cleaned = sanitize_ptbr(returned[idx])
            ok, reason = validate_pair(unique_strings[idx], cleaned)
            if ok:
                cache[key] = cleaned
                added += 1
            else:
                invalid[idx] = reason

    save_cache_atomic(cache)
    return added, invalid, failed_batches, quota_retry


async def run_pass_with_backoff(
    batches_list,
    unique_strings,
    cache,
    *,
    initial_wave_size: int,
    max_wave_size: int,
    repair_notes=None,
    prefix: str = "Main",
):
    queue = [(i + 1, b) for i, b in enumerate(batches_list)]
    cur_wave_size = initial_wave_size
    consec_zero_quota = 0
    all_errors = {}
    total_strings = len(unique_strings)
    max_waves = len(batches_list) * 3 + 20
    start_ts = time.time()

    wave_idx = 0
    while queue and wave_idx < max_waves:
        wave_idx += 1
        wave = queue[:cur_wave_size]
        queue = queue[cur_wave_size:]

        added, invalid, failed_b, quota_retry = await run_wave(
            wave,
            unique_strings,
            cache,
            repair_notes=repair_notes,
            prefix=prefix,
        )
        all_errors.update(invalid)
        for idx in list(all_errors.keys()):
            if str(idx) in cache:
                del all_errors[idx]

        elapsed = int(time.time() - start_ts)
        log(
            f"{prefix} wave {wave_idx} (queued={len(queue)}, ws={cur_wave_size}): "
            f"+{added} cached ({len(cache)}/{total_strings}), "
            f"invalid={len(invalid)}, failed_batches={failed_b}, "
            f"quota_retry={len(quota_retry)}, elapsed={elapsed}s"
        )

        if quota_retry:
            queue = quota_retry + queue
            cur_wave_size = max(2, cur_wave_size // 2)
            if added == 0:
                consec_zero_quota += 1
                if consec_zero_quota >= 4:
                    log(
                        f"{prefix}: aborting after {consec_zero_quota} consecutive "
                        f"zero-progress quota waves."
                    )
                    return all_errors, True
                backoff = min(120, 15 * (2 ** (consec_zero_quota - 1)))
            else:
                consec_zero_quota = 0
                backoff = 15
            log(f"{prefix}: quota backoff sleeping {backoff}s (next ws={cur_wave_size})...")
            await asyncio.sleep(backoff)
        else:
            consec_zero_quota = 0
            cur_wave_size = min(max_wave_size, cur_wave_size + 1)
            if queue:
                await asyncio.sleep(2)

    if queue:
        log(f"{prefix}: stopped after reaching safety cap max_waves={max_waves} with {len(queue)} batches queued.")
        return all_errors, True
    return all_errors, False


with open(UNIQUE_PATH, "r", encoding="utf-8") as f:
    unique_strings = json.load(f)

cache = load_cache()
total_strings = len(unique_strings)
log(f"Loaded {total_strings} unique strings, {len(cache)} already cached.")

phase("Main Translation Pass")
missing_main = [i for i in range(total_strings) if str(i) not in cache]
pending_batches = pack_batches(missing_main, unique_strings, char_budget=9500, max_items=140)
log(f"Pending strings for main pass: {len(missing_main)} packed into {len(pending_batches)} batches")

all_errors = {}
quota_aborted = False
if pending_batches:
    all_errors, quota_aborted = await run_pass_with_backoff(
        pending_batches,
        unique_strings,
        cache,
        initial_wave_size=8,
        max_wave_size=8,
        prefix="Main",
    )

for repair_round in range(1, 4):
    if quota_aborted:
        log(f"Skipping Repair Pass {repair_round} due to quota abort.")
        break
    missing_indices = [i for i in range(total_strings) if str(i) not in cache]
    if not missing_indices:
        log("All strings translated and validated!")
        break

    phase(f"Repair Pass {repair_round}")
    repair_batches = pack_batches(missing_indices, unique_strings, char_budget=3500, max_items=25)
    log(f"Repair round {repair_round}: {len(missing_indices)} remaining strings in {len(repair_batches)} batches")
    new_errors, quota_aborted = await run_pass_with_backoff(
        repair_batches,
        unique_strings,
        cache,
        initial_wave_size=6,
        max_wave_size=6,
        repair_notes=all_errors,
        prefix=f"Repair{repair_round}",
    )
    all_errors = new_errors

untranslated_path = os.path.join(ROOT, "traducao", "work", "untranslated_remaining.json")
remaining = [i for i in range(total_strings) if str(i) not in cache]
if remaining:
    with open(untranslated_path, "w", encoding="utf-8") as f:
        json.dump(
            [
                {
                    "i": idx,
                    "s": unique_strings[idx],
                    "err": all_errors.get(idx, "quota_aborted" if quota_aborted else "unknown"),
                }
                for idx in remaining
            ],
            f,
            ensure_ascii=False,
            indent=2,
        )
    log(f"WARNING: {len(remaining)} strings still remaining. Saved to {untranslated_path}")
else:
    if os.path.exists(untranslated_path):
        os.remove(untranslated_path)
    log(f"SUCCESS: 100% translated ({len(cache)}/{total_strings} strings)!")
