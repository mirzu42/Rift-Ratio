import csv
import json
import os
import requests

PATCH = "latest"
HOST = "raw.communitydragon.org"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(SCRIPT_DIR, "cdragon_cache")
VERSION_FILE = os.path.join(CACHE_DIR, "patch_version.txt")
JSON_PATH = os.path.join(SCRIPT_DIR, "league_all_ratios.json")
CSV_PATH = os.path.join(SCRIPT_DIR, "league_all_ratios.csv")

def extract_ratios():
    os.makedirs(CACHE_DIR, exist_ok=True)

    status_url = f"https://{HOST}/status.live.txt"
    live_patch = requests.get(status_url).text.strip()

    cached_patch = ""
    if os.path.exists(VERSION_FILE):
        with open(VERSION_FILE, "r", encoding="utf-8") as vf:
            cached_patch = vf.read().strip()

    use_cache = (live_patch == cached_patch) and bool(live_patch)
    if use_cache:
        print(f"Cache matches live patch ({live_patch}) - loading local files...")
    else:
        print(f"New patch detected (live: {live_patch}, cached: {cached_patch or 'none'}) - downloading fresh data...")

    summary_cache = os.path.join(CACHE_DIR, "champion-summary.json")
    if use_cache and os.path.exists(summary_cache):
        with open(summary_cache, "r", encoding="utf-8") as sf:
            summary_data = json.load(sf)
    else:
        summary_url = f"https://{HOST}/{PATCH}/plugins/rcp-be-lol-game-data/global/default/v1/champion-summary.json"
        summary_data = requests.get(summary_url).json()
        with open(summary_cache, "w", encoding="utf-8") as sf:
            json.dump(summary_data, sf)

    champs = [
        c for c in summary_data
        if c["id"] > 0 and not c["alias"].lower().startswith("jade_")
    ]

    EXCLUDED_CALC_KEYWORDS = (
        "minion", "monster", "cooldown", "haste",
        "stack", "soul", "mist", "feast",
        "recharge", "ammo", "reload", "duration"
    )

    SINGLE_TARGET_BONUS_KEYWORDS = (
        "wall", "sweetspot", "edge", "center",
        "empowered", "bonusdamage", "secondhit", "recast"
    )
    AOE_CEILING_KEYWORDS = ("totalmax", "maxtotal", "alltargets", "aoe")

    SHAPESHIFTER_4_RANK_ULTS = {"Elise", "Jayce", "Karma", "Nidalee"}
    SIX_RANK_BASIC_CHAMPS = {"Udyr"}

    STAT_NAMES = {
        0: "AP",
        1: "Armor",
        2: "AD",
        4: "Attack Speed",
        6: "MR",
        7: "Move Speed",
        8: "Crit Chance",
        9: "Crit Damage",
        10: "Attack Speed",
        12: "HP",
        14: "Heal & Shield Power",
        16: "Missing HP",
        18: "Life Steal",
        29: "Lethality",
        31: "Attack Speed",
    }

    FORMULA_PREFIX = {
        0: "",
        1: "Base ",
        2: "Bonus ",
    }

    def format_stat_label(stat_id, formula_id):
        base_name = STAT_NAMES.get(stat_id, f"Stat_{stat_id}")
        if stat_id == 0:
            return "AP"
        prefix = FORMULA_PREFIX.get(formula_id, "")
        return f"{prefix}{base_name}"

    def classify_calc(calc_name, slot):
        name = calc_name.lower()
        if any(kw in name for kw in ("store", "storage", "cap", "greyhealth", "resist", "armor", "mr", "steal", "shred", "reduction")):
            return "Utility / Cap"
        if any(kw in name for kw in ("shield", "heal", "vamp", "regen", "healthrestore")):
            return "Heal / Shield"
        return "Damage"

    def get_max_rank_slice(champ_name, slot, ability_group, pct_vec):
        is_ult = (slot == "R") or ability_group.endswith("RAbility")
        is_passive = (slot == "P") or ability_group.endswith("PassiveAbility")

        if is_passive:
            return pct_vec[1:2]
        if is_ult:
            if champ_name in SHAPESHIFTER_4_RANK_ULTS:
                return pct_vec[1:5]
            if champ_name == "Udyr":
                return pct_vec[1:7]
            return pct_vec[1:4]
        if champ_name in SIX_RANK_BASIC_CHAMPS:
            return pct_vec[1:7]
        return pct_vec[1:6]

    def get_part_numeric(part, data_values):
        if not isinstance(part, dict):
            return [0.0] * 7
        p_type = part.get("__type", "")
        if p_type == "NumberCalculationPart":
            return [float(part.get("mNumber", 0.0))] * 7
        if p_type == "NamedDataValueCalculationPart":
            vals = data_values.get(part.get("mDataValue"), [0.0] * 7)
            vec = (vals + [vals[-1]] * 7)[:7] if vals else [0.0] * 7
            if max(vec[1:4]) >= 50.0:
                return [0.0] * 7
            return vec
        return [0.0] * 7

    def collect_part_stats(part, data_values):
        if not isinstance(part, dict):
            return {}
        p_type = part.get("__type", "")
        stat = part.get("mStat", 0)
        formula = part.get("mStatFormula", 0)

        if p_type == "StatByNamedDataValueCalculationPart":
            vals = data_values.get(part.get("mDataValue"), [0.0] * 7)
            vec = (vals + [vals[-1]] * 7)[:7] if vals else [0.0] * 7
            if stat in (4, 8, 9) and vec and max(vec) >= 2.5:
                vec = [v / 100.0 for v in vec]
            return {(stat, formula): vec} if any(vec) else {}

        if p_type == "StatByCoefficientCalculationPart":
            coeff = float(part.get("mCoefficient", 0.0))
            if stat in (4, 8, 9) and coeff >= 2.5:
                coeff /= 100.0
            return {(stat, formula): [coeff] * 7} if coeff != 0.0 else {}

        if p_type == "StatBySubPartCalculationPart":
            sub_num = get_part_numeric(part.get("mSubpart"), data_values)
            if stat in (4, 8, 9) and sub_num and max(sub_num) >= 2.5:
                sub_num = [v / 100.0 for v in sub_num]
            return {(stat, formula): sub_num} if any(sub_num) else {}

        if p_type in ("SumOfSubPartsCalculationPart", "SubPartsCalculationPart"):
            combined = {}
            for sub in part.get("mSubparts", []):
                for k, vec in collect_part_stats(sub, data_values).items():
                    prev = combined.get(k, [0.0] * 7)
                    combined[k] = [a + b for a, b in zip(prev, vec)]
            return combined

        if p_type == "ProductOfSubPartsCalculationPart":
            s1 = collect_part_stats(part.get("mPart1"), data_values)
            s2 = collect_part_stats(part.get("mPart2"), data_values)
            n1 = get_part_numeric(part.get("mPart1"), data_values)
            n2 = get_part_numeric(part.get("mPart2"), data_values)
            out = {}
            if s1 and any(n2) and max(n2) != 100.0:
                for k, vec in s1.items():
                    out[k] = [a * b for a, b in zip(vec, n2)]
            elif s2 and any(n1) and max(n1) != 100.0:
                for k, vec in s2.items():
                    out[k] = [a * b for a, b in zip(vec, n1)]
            return out

        return {}

    def resolve_calc_stats(calc_name, calcs, data_values, seen=None):
        if seen is None:
            seen = set()
        if calc_name in seen or calc_name not in calcs:
            return {}
        seen.add(calc_name)

        if calc_name.startswith("{") or any(kw in calc_name.lower() for kw in EXCLUDED_CALC_KEYWORDS):
            return {}

        calc = calcs[calc_name]
        if not isinstance(calc, dict):
            return {}

        if calc.get("mDisplayAsPercent") is True:
            return {}
        if "crit" in calc_name.lower():
            return {}

        c_type = calc.get("__type", "")
        mult = get_part_numeric(calc.get("mMultiplier"), data_values)

        if c_type == "GameCalculationModified":
            base_name = calc.get("mModifiedGameCalculation")
            base_map = resolve_calc_stats(base_name, calcs, data_values, seen.copy())
            if any(mult) and max(mult) != 100.0:
                return {k: [a * b for a, b in zip(v, mult)] for k, v in base_map.items()}
            return base_map

        combined = {}
        for part in calc.get("mFormulaParts", []):
            for k, vec in collect_part_stats(part, data_values).items():
                prev = combined.get(k, [0.0] * 7)
                combined[k] = [a + b for a, b in zip(prev, vec)]

        if any(mult) and max(mult) != 100.0:
            combined = {k: [a * b for a, b in zip(v, mult)] for k, v in combined.items()}

        return combined
    all_ratios = []
    downloaded_count = 0

    for idx, c in enumerate(champs, start=1):
        alias = c["alias"].lower()
        champ_cache_file = os.path.join(CACHE_DIR, f"{alias}.bin.json")

        if use_cache and os.path.exists(champ_cache_file):
            with open(champ_cache_file, "r", encoding="utf-8") as cf:
                bin_data = json.load(cf)
        else:
            bin_url = f"https://{HOST}/{PATCH}/game/data/characters/{alias}/{alias}.bin.json"
            res = requests.get(bin_url)
            if res.status_code != 200:
                continue
            bin_data = res.json()
            with open(champ_cache_file, "w", encoding="utf-8") as cf:
                json.dump(bin_data, cf)
            downloaded_count += 1

        spell_to_slot = {}
        for key, obj in bin_data.items():
            if isinstance(obj, dict) and obj.get("__type") == "CharacterRecord":
                root_spells = obj.get("spells", [])
                for slot_idx, slot_label in enumerate(["Q", "W", "E", "R"]):
                    if slot_idx < len(root_spells):
                        spell_to_slot[root_spells[slot_idx]] = slot_label
                passive_spell = obj.get("mCharacterPassiveSpell")
                if passive_spell:
                    spell_to_slot[passive_spell] = "P"

        spell_to_ability = {}
        ability_to_slot = {}
        for key, obj in bin_data.items():
            if isinstance(obj, dict) and obj.get("__type") == "AbilityObject":
                ability_name = obj.get("mName", key.split("/")[-1])
                children = obj.get("mChildSpells", [])
                detected_slot = ""
                for child in children:
                    spell_to_ability[child] = ability_name
                    if child in spell_to_slot:
                        detected_slot = spell_to_slot[child]
                if detected_slot:
                    ability_to_slot[ability_name] = detected_slot

        grouped_calcs = {}

        for key, obj in bin_data.items():
            if not isinstance(obj, dict) or obj.get("__type") != "SpellObject":
                continue

            spell = obj.get("mSpell", {})
            spell_name = obj.get("mScriptName", key.split("/")[-1])
            ability_group = spell_to_ability.get(key, spell_name)
            slot = ability_to_slot.get(ability_group, spell_to_slot.get(key, ""))

            data_values = {
                dv["name"]: dv.get("values", [])
                for dv in spell.get("DataValues", [])
                if "name" in dv
            }

            calcs = spell.get("mSpellCalculations", {})
            for calc_name in calcs:
                stat_map = resolve_calc_stats(calc_name, calcs, data_values)
                for (stat_id, formula_id), ratio_vec in stat_map.items():
                    stat_label = format_stat_label(stat_id, formula_id)
                    pct_vec = [round(v * 100, 2) for v in ratio_vec]
                    ranks = get_max_rank_slice(c["name"], slot, ability_group, pct_vec)
                    if ranks and max(ranks) > 0:
                        grouped_calcs.setdefault((ability_group, stat_label), []).append({
                            "slot": slot,
                            "spell": spell_name,
                            "calc": calc_name,
                            "ranks": ranks,
                            "max_pct": max(ranks)
                        })

        for (ability_group, stat_label), entries in grouped_calcs.items():
            unique_entries = []
            seen_vecs = set()
            for e in entries:
                vec_key = tuple(e["ranks"])
                if vec_key not in seen_vecs:
                    seen_vecs.add(vec_key)
                    unique_entries.append(e)

            unique_entries.sort(key=lambda x: x["max_pct"], reverse=True)
            best = unique_entries[0]
            slot = best["slot"]

            single_entries = [
                e for e in unique_entries
                if not any(kw in e["calc"].lower() for kw in AOE_CEILING_KEYWORDS)
            ] or unique_entries

            best_single = single_entries[0]
            has_explicit_total = any("total" in e["calc"].lower() for e in single_entries)
            has_single_target_bonus = any(
                any(kw in e["calc"].lower() for kw in SINGLE_TARGET_BONUS_KEYWORDS)
                for e in single_entries
            )
            is_ult = (slot == "R") or ability_group.endswith("RAbility")
            is_passive = (slot == "P") or ability_group.endswith("PassiveAbility")

            if len(single_entries) > 1 and has_single_target_bonus and not has_explicit_total and not is_ult and not is_passive:
                combined_ranks = [sum(col) for col in zip(*(e["ranks"] for e in single_entries))]
                single_target_pct = round(max(combined_ranks), 2)
            else:
                single_target_pct = best_single["max_pct"]

            if any(any(kw in e["calc"].lower() for kw in AOE_CEILING_KEYWORDS) for e in unique_entries):
                aoe_ceiling_pct = best["max_pct"]
            elif len(single_entries) > 1 and not has_explicit_total and not is_ult and not is_passive:
                all_sum = [sum(col) for col in zip(*(e["ranks"] for e in single_entries))]
                aoe_ceiling_pct = round(max(all_sum), 2)
            else:
                aoe_ceiling_pct = single_target_pct

            breakdown = " + ".join(f"{e['calc']} ({e['max_pct']}%)" for e in unique_entries)
            padded_ranks = (best_single["ranks"] + [""] * 6)[:6]

            row = {
                "champion": c["name"],
                "slot": slot,
                "ability": ability_group,
                "scaling_stat": stat_label,
                "effect_type": classify_calc(best_single["calc"], slot),
                "primary_calc": best_single["calc"],
                "single_target_pct": single_target_pct,
                "aoe_ceiling_pct": aoe_ceiling_pct,
                "max_single_calc_pct": best_single["max_pct"],
                "combined_parts_pct": single_target_pct,
                "components": breakdown
            }
            for rank_num, val in enumerate(padded_ranks, start=1):
                row[f"rank_{rank_num}_pct"] = val

            all_ratios.append(row)

    if live_patch:
        with open(VERSION_FILE, "w", encoding="utf-8") as vf:
            vf.write(live_patch)

    with open(JSON_PATH, "w", encoding="utf-8") as jf:
        json.dump(all_ratios, jf, indent=2)

    all_ratios.sort(key=lambda x: x["single_target_pct"], reverse=True)
    csv_fields = [
        "champion", "slot", "ability", "scaling_stat", "effect_type", "primary_calc",
        "rank_1_pct", "rank_2_pct", "rank_3_pct", "rank_4_pct", "rank_5_pct", "rank_6_pct",
        "single_target_pct", "aoe_ceiling_pct", "max_single_calc_pct", "components"
    ]

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as cf:
        writer = csv.DictWriter(cf, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_ratios)

    print(f"\nDone! Patch: {live_patch} | Saved {len(all_ratios)} stat-scaling entries to {CSV_PATH}")
    
if __name__ == "__main__":
    extract_ratios()
