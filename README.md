# Rift Ratio

An automated, patch-aware League of Legends scaling analyzer that extracts live champion spell formulas directly from Community Dragon and generates an interactive leaderboard comparing single-target, AoE, and full-kit ratios across AP, AD, HP, Armor, MR, Lethality, and utility stats.

## Features

- **Live Client Formula Parsing:** Extracts raw `mSpellCalculations` and `DataValues` directly from Community Dragon's `.bin.json` game files—no stale third-party databases or manual wiki scraping.
- **Smart Local Patch Caching:** Checks `status.live.txt` on startup and caches champion `.bin.json` files locally in `cdragon_cache/`. Subsequent runs complete in under a second until Riot deploys a new patch.
- **Multi-Stat Support:** Automatically detects and labels scaling across **AP**, **Total AD**, **Bonus AD**, **HP**, **Armor**, **MR**, **Move Speed**, **Attack Speed**, **Crit Chance**, **Lethality**, and **Heal & Shield Power**.
- **Interactive HTML Leaderboard (`league_all_ratios.html`):**
  - **Individual Abilities vs. Full-Kit Combo (`P+Q+W+E+R`):** Switch between comparing single abilities and full-rotation scaling totals.
  - **Single-Target Max vs. AoE / Multi-Target Ceiling:** Toggle between realistic single-target burst (including conditional bonuses like Briar E wall-slams) and multi-target AoE ceilings (like Sivir W 8-bounce totals).
  - **Hybrid & Combined Stat Modes:** View individual stats separately or combine **AP + AD + Bonus AD** / **All Scaling Stats** for hybrid champions.
  - **Effect Type & Slot Filters:** Filter by **Damage Only**, **Heal / Shield**, or **Utility / Cap**, and isolate **P / Q / W / E / R** slots with dynamic re-ranking.
- **CSV & JSON Exports:** Outputs clean, spreadsheet-ready `league_all_ratios.csv` and `league_all_ratios.json` files alongside the HTML report.

## Project Structure

```text
lol-scaling-explorer/
├── main.py                  # Entry point: runs extraction, builds HTML, and opens browser
├── all_ratios.py            # Fetches/caches CDragon .bin.json files and parses spell formulas
├── make_pretty_list.py      # Generates the interactive dark-mode HTML leaderboard
├── cdragon_cache/           # Auto-generated local cache of live patch .bin.json files
├── league_all_ratios.csv    # Exported scaling table (sorted highest to lowest)
├── league_all_ratios.json   # Full structured JSON dataset
└── league_all_ratios.html   # Interactive browser leaderboard
```

## Quick Start

### Prerequisites
- Python 3.10+
- `requests` library

```bash
pip install requests
```

### Run the Application
```bash
python main.py
```

On the first run, `main.py` downloads the current patch's champion `.bin.json` files (~170 champions, taking ~30–45 seconds), generates the CSV/JSON/HTML outputs, and opens `league_all_ratios.html` in your default browser. Every run after that uses `cdragon_cache/` and finishes in ~1 second until a new League patch goes live.

## Running Modules Individually

- **Re-extract data only (updates JSON & CSV):**
  ```bash
  python all_ratios.py
  ```
- **Rebuild the HTML leaderboard from existing JSON:**
  ```bash
  python make_pretty_list.py
  ```

## How Formula Resolution Works

Riot's client `.bin` files store ability scaling inside `mSpellCalculations` trees (`GameCalculation` and `GameCalculationModified`) rather than flat numbers. `all_ratios.py` resolves nested sub-parts (`SumOfSubPartsCalculationPart`, `ProductOfSubPartsCalculationPart`), maps `mStat` and `mStatFormula` enums to human-readable stats, caps ultimates to their valid in-game rank slice (`Ranks 1–3` for standard ultimates, `1–4` for shapeshifters, `1–6` for Udyr), and excludes non-combat tooltip timers and per-stack counters.

## Disclaimer

This project is not endorsed by Riot Games and does not reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Game data is sourced via [Community Dragon](https://communitydragon.org).
