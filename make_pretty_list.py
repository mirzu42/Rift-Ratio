import html
import json
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(SCRIPT_DIR, "league_all_ratios.json")
HTML_PATH = os.path.join(SCRIPT_DIR, "league_all_ratios.html")

def build_html():

  with open(JSON_PATH, "r", encoding="utf-8") as f:
      data = json.load(f)

  ranked = [
      row for row in data
      if row.get("single_target_pct", row.get("combined_parts_pct", 0)) > 0
  ]
  ranked.sort(
      key=lambda x: x.get("single_target_pct", x.get("combined_parts_pct", 0)),
      reverse=True
  )

  all_stats = sorted({row.get("scaling_stat", "AP") for row in ranked})
  stat_options_html = [
      '<option value="ALL">Individual Stats (All)</option>',
      '<option value="HYBRID_AD_AP">Combined: AP + AD + Bonus AD</option>',
      '<option value="HYBRID_ALL">Combined: All Scaling Stats</option>',
  ]
  for st in all_stats:
      esc_st = html.escape(st)
      stat_options_html.append(f'<option value="{esc_st}">Only: {esc_st}</option>')

  def get_stat_class(stat_label):
      s = stat_label.lower()
      if "hybrid" in s or "combined" in s or stat_label in ("AP + AD", "All Stats"):
          return "stat-hybrid"
      if s == "ap":
          return "stat-ap"
      if "ad" in s:
          return "stat-ad"
      if "hp" in s:
          return "stat-hp"
      if "armor" in s or "mr" in s:
          return "stat-def"
      return "stat-util"

  def get_effect_badge(effect_type):
      if effect_type == "Heal / Shield":
          return '<span class="badge badge-heal">Heal / Shield</span>'
      if effect_type == "Utility / Cap":
          return '<span class="badge badge-util">Utility / Cap</span>'
      return ""

  ability_rows_html = []
  for idx, row in enumerate(ranked, start=1):
      champ = html.escape(str(row["champion"]))
      slot = html.escape(str(row.get("slot", "")))
      ability = html.escape(str(row.get("ability", "")))
      stat_label = str(row.get("scaling_stat", "AP"))
      esc_stat = html.escape(stat_label)
      stat_cls = get_stat_class(stat_label)

      effect_type = str(row.get("effect_type", "Damage"))
      esc_effect = html.escape(effect_type)
      effect_badge = get_effect_badge(effect_type)

      primary_calc = html.escape(str(row.get("primary_calc", "")))
      components = html.escape(str(row.get("components", primary_calc)))

      base_pct = row.get("max_single_calc_pct", 0)
      st_pct = row.get("single_target_pct", base_pct)
      aoe_pct = row.get("aoe_ceiling_pct", st_pct)
      has_combo = st_pct > base_pct
      has_aoe = aoe_pct > st_pct

      rank_vals = [
          row.get(f"rank_{r}_pct")
          for r in range(1, 7)
          if row.get(f"rank_{r}_pct") not in ("", None)
      ]
      if not rank_vals:
          progression = "-"
      elif len(set(rank_vals)) == 1:
          progression = f"{rank_vals[0]}% (all ranks)"
      else:
          progression = " &rarr; ".join(f"{v}%" for v in rank_vals)

      slot_badge = f'<span class="slot-badge">{slot}</span>' if slot else ""
      combo_badge = '<span class="badge">Conditional</span>' if has_combo else ""
      aoe_badge = '<span class="badge badge-aoe">Multi-Target AoE</span>' if has_aoe else ""
      st_sub = f"Base hit: {base_pct}%" if has_combo else ""
      aoe_sub = f"Single-target: {st_pct}%" if has_aoe else st_sub

      ability_rows_html.append(f"""
      <tr data-view="ability"
          data-mode="single_stat"
          data-search="{champ.lower()} {ability.lower()} {esc_stat.lower()} {esc_effect.lower()} {components.lower()}"
          data-stat="{esc_stat}"
          data-effect="{esc_effect}"
          data-slot="{slot}"
          data-st="{st_pct}"
          data-aoe="{aoe_pct}">
        <td class="rank">#{idx}</td>
        <td class="champ">{champ}</td>
        <td class="spell">
          <div>{slot_badge}<strong>{ability}</strong> {effect_badge}{combo_badge}{aoe_badge}</div>
          <div class="components">{components}</div>
        </td>
        <td><span class="stat-pill {stat_cls}">{esc_stat}</span></td>
        <td class="prog">{progression}</td>
        <td class="ratio-cell">
          <div class="bar-wrap">
            <div class="bar {'bar-combo' if has_combo else ''}" style="width: 100%"></div>
            <span class="pct">{st_pct}% {esc_stat}</span>
          </div>
          <div class="sub-pct" data-st-sub="{st_sub}" data-aoe-sub="{aoe_sub}">{st_sub}</div>
        </td>
      </tr>
      """)
  AD_AP_STATS = {"AP", "AD", "Bonus AD", "Base AD"}

  def build_hybrid_ability_rows(mode_key, stat_filter_set, pill_label):
      grouped = {}
      for row in ranked:
          st_name = str(row.get("scaling_stat", "AP"))
          if stat_filter_set is not None and st_name not in stat_filter_set:
              continue
          key = (str(row["champion"]), str(row.get("slot", "")), str(row.get("ability", "")), str(row.get("effect_type", "Damage")))
          entry = grouped.setdefault(key, {"st_parts": [], "aoe_parts": [], "st_sum": 0.0, "aoe_sum": 0.0})
          st_val = float(row.get("single_target_pct", 0))
          aoe_val = float(row.get("aoe_ceiling_pct", st_val))
          if st_val > 0:
              entry["st_parts"].append(f"{st_val}% {st_name}")
              entry["st_sum"] = round(entry["st_sum"] + st_val, 2)
          if aoe_val > 0:
              entry["aoe_parts"].append(f"{aoe_val}% {st_name}")
              entry["aoe_sum"] = round(entry["aoe_sum"] + aoe_val, 2)

      out_rows = []
      for (champ_name, slot_raw, ability_raw, effect_type), info in grouped.items():
          if info["st_sum"] <= 0 and info["aoe_sum"] <= 0:
              continue
          champ = html.escape(champ_name)
          slot = html.escape(slot_raw)
          ability = html.escape(ability_raw)
          esc_effect = html.escape(effect_type)
          effect_badge = get_effect_badge(effect_type)
          st_comp = html.escape(" + ".join(info["st_parts"]))
          aoe_comp = html.escape(" + ".join(info["aoe_parts"]))
          slot_badge = f'<span class="slot-badge">{slot}</span>' if slot else ""
          is_multi_stat = len(info["st_parts"]) > 1
          hybrid_badge = '<span class="badge">Hybrid Scaling</span>' if is_multi_stat else ""
          aoe_sub = f"Single-target: {info['st_sum']}%" if info["aoe_sum"] > info["st_sum"] else ""

          out_rows.append(f"""
          <tr data-view="ability"
              data-mode="{mode_key}"
              data-search="{champ.lower()} {ability.lower()} {st_comp.lower()} {aoe_comp.lower()}"
              data-stat="{pill_label}"
              data-effect="{esc_effect}"
              data-slot="{slot}"
              data-st="{info['st_sum']}"
              data-aoe="{info['aoe_sum']}"
              style="display: none;">
            <td class="rank">#-</td>
            <td class="champ">{champ}</td>
            <td class="spell">
              <div>{slot_badge}<strong>{ability}</strong> {effect_badge}{hybrid_badge}</div>
              <div class="components kit-breakdown" data-st-comp="{st_comp}" data-aoe-comp="{aoe_comp}">{st_comp}</div>
            </td>
            <td><span class="stat-pill stat-hybrid">{pill_label}</span></td>
            <td class="prog">Max Rank Combined</td>
            <td class="ratio-cell">
              <div class="bar-wrap">
                <div class="bar {'bar-combo' if is_multi_stat else ''}" style="width: 100%"></div>
                <span class="pct">{info['st_sum']}% {pill_label}</span>
              </div>
              <div class="sub-pct" data-st-sub="" data-aoe-sub="{aoe_sub}"></div>
            </td>
          </tr>
          """)
      return out_rows

  ability_rows_html.extend(build_hybrid_ability_rows("HYBRID_AD_AP", AD_AP_STATS, "AP + AD"))
  ability_rows_html.extend(build_hybrid_ability_rows("HYBRID_ALL", None, "All Stats"))

  SLOT_ORDER = {"P": 0, "Q": 1, "W": 2, "E": 3, "R": 4}
  kit_rows_html = []

  def build_kit_rows(mode_key, per_stat_mode, stat_filter_set, pill_override=None):
      kits = {}
      for row in ranked:
          if row.get("effect_type", "Damage") != "Damage":
              continue
          st_name = str(row.get("scaling_stat", "AP"))
          if stat_filter_set is not None and st_name not in stat_filter_set:
              continue
          champ_name = str(row["champion"])
          slot = str(row.get("slot", "")) or str(row.get("ability", ""))
          st_val = float(row.get("single_target_pct", 0))
          aoe_val = float(row.get("aoe_ceiling_pct", st_val))

          g_key = (champ_name, st_name if per_stat_mode else mode_key)
          slot_map = kits.setdefault(g_key, {})
          stat_bucket = slot_map.setdefault(slot, {}).setdefault(st_name, {"st": 0.0, "aoe": 0.0})
          if st_val > stat_bucket["st"]:
              stat_bucket["st"] = st_val
          if aoe_val > stat_bucket["aoe"]:
              stat_bucket["aoe"] = aoe_val

      for (champ_name, group_stat), slot_map in kits.items():
          ordered_slots = sorted(slot_map.keys(), key=lambda s: (SLOT_ORDER.get(s, 9), s))
          st_total = 0.0
          aoe_total = 0.0
          st_parts = []
          aoe_parts = []

          for s in ordered_slots:
              buckets = slot_map[s]
              s_st = round(sum(b["st"] for b in buckets.values()), 2)
              s_aoe = round(sum(b["aoe"] for b in buckets.values()), 2)
              st_total = round(st_total + s_st, 2)
              aoe_total = round(aoe_total + s_aoe, 2)
              if per_stat_mode:
                  if s_st > 0:
                      st_parts.append(f"{html.escape(s)}: {s_st}%")
                  if s_aoe > 0:
                      aoe_parts.append(f"{html.escape(s)}: {s_aoe}%")
              else:
                  sub_st = " + ".join(f"{b['st']}% {k}" for k, b in buckets.items() if b["st"] > 0)
                  sub_aoe = " + ".join(f"{b['aoe']}% {k}" for k, b in buckets.items() if b["aoe"] > 0)
                  if sub_st:
                      st_parts.append(f"{html.escape(s)} ({sub_st})")
                  if sub_aoe:
                      aoe_parts.append(f"{html.escape(s)} ({sub_aoe})")

          if st_total <= 0 and aoe_total <= 0:
              continue

          champ = html.escape(champ_name)
          disp_stat = html.escape(pill_override if pill_override else group_stat)
          stat_cls = get_stat_class(disp_stat)
          st_comp = " + ".join(st_parts)
          aoe_comp = " + ".join(aoe_parts)
          slot_pills = " ".join(f'<span class="slot-badge">{html.escape(s)}</span>' for s in ordered_slots)
          aoe_sub = f"Single-target kit: {st_total}%" if aoe_total > st_total else ""

          kit_rows_html.append(f"""
          <tr data-view="kit"
              data-mode="{mode_key}"
              data-search="{champ.lower()} {disp_stat.lower()} {st_comp.lower()} {aoe_comp.lower()}"
              data-stat="{disp_stat}"
              data-effect="Damage"
              data-slot="ALL"
              data-st="{st_total}"
              data-aoe="{aoe_total}"
              style="display: none;">
            <td class="rank">#-</td>
            <td class="champ">{champ}</td>
            <td class="spell">
              <div>{slot_pills}<strong>Full Damage Kit ({len(ordered_slots)} slots)</strong></div>
              <div class="components kit-breakdown" data-st-comp="{st_comp}" data-aoe-comp="{aoe_comp}">{st_comp}</div>
            </td>
            <td><span class="stat-pill {stat_cls}">{disp_stat}</span></td>
            <td class="prog">Max Rank Damage Kit</td>
            <td class="ratio-cell">
              <div class="bar-wrap">
                <div class="bar bar-combo" style="width: 100%"></div>
                <span class="pct">{st_total}% {disp_stat}</span>
              </div>
              <div class="sub-pct" data-st-sub="" data-aoe-sub="{aoe_sub}"></div>
            </td>
          </tr>
          """)

  build_kit_rows("single_stat", True, None)
  build_kit_rows("HYBRID_AD_AP", False, AD_AP_STATS, "AP + AD")
  build_kit_rows("HYBRID_ALL", False, None, "All Stats")
  css_block = """
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0b0e14; color: #e6edf3; margin: 0; padding: 2rem; }
    .container { max-width: 1320px; margin: 0 auto; }
    h1 { color: #c8aa6e; margin-bottom: 0.25rem; }
    .subtitle { color: #8b949e; margin-bottom: 1.25rem; }
    .controls { display: flex; flex-wrap: wrap; gap: 0.65rem; margin-bottom: 1.5rem; align-items: center; }
    input[type="text"], select { padding: 0.68rem 0.85rem; font-size: 0.92rem; background: #161b22; border: 1px solid #30363d; border-radius: 8px; color: #e6edf3; }
    input[type="text"] { flex: 1; min-width: 200px; }
    .btn-group { display: flex; gap: 0.3rem; }
    .filter-btn { padding: 0.65rem 0.8rem; background: #161b22; border: 1px solid #30363d; border-radius: 8px; color: #adbac7; cursor: pointer; font-weight: 600; font-size: 0.86rem; }
    .filter-btn.active { background: #2d2312; border-color: #c8aa6e; color: #c8aa6e; }
    .mode-btn.aoe-active { background: #132a3e; border-color: #58a6ff; color: #58a6ff; }
    .kit-btn.kit-active { background: #231838; border-color: #d2a8ff; color: #d2a8ff; }
    table { width: 100%; border-collapse: collapse; background: #161b22; border-radius: 10px; overflow: hidden; }
    th, td { padding: 0.8rem 0.9rem; text-align: left; border-bottom: 1px solid #21262d; vertical-align: middle; }
    th { background: #1f242d; color: #c8aa6e; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; }
    tr:hover { background: #1c2128; }
    .rank { color: #8b949e; font-weight: bold; width: 52px; }
    .champ { font-weight: 600; color: #58a6ff; width: 135px; }
    .slot-badge { display: inline-block; background: #21262d; color: #e6edf3; border: 1px solid #30363d; font-size: 0.75rem; font-weight: 700; padding: 0.1rem 0.4rem; border-radius: 4px; margin-right: 0.35rem; }
    .components { color: #8b949e; font-size: 0.8rem; margin-top: 0.25rem; }
    .badge { display: inline-block; background: rgba(200, 170, 110, 0.15); color: #c8aa6e; border: 1px solid rgba(200, 170, 110, 0.4); font-size: 0.7rem; padding: 0.08rem 0.42rem; border-radius: 999px; margin-left: 0.4rem; }
    .badge-aoe { background: rgba(88, 166, 255, 0.15); color: #79c0ff; border-color: rgba(88, 166, 255, 0.4); }
    .badge-heal { background: rgba(63, 185, 80, 0.15); color: #7ee787; border-color: rgba(63, 185, 80, 0.4); }
    .badge-util { background: rgba(139, 148, 158, 0.18); color: #c9d1d9; border-color: rgba(139, 148, 158, 0.4); }
    .stat-pill { display: inline-block; font-size: 0.78rem; font-weight: 700; padding: 0.2rem 0.55rem; border-radius: 6px; white-space: nowrap; }
    .stat-ap { background: rgba(163, 113, 247, 0.18); color: #d2a8ff; border: 1px solid rgba(163, 113, 247, 0.4); }
    .stat-ad { background: rgba(240, 136, 62, 0.18); color: #ffa657; border: 1px solid rgba(240, 136, 62, 0.4); }
    .stat-hp { background: rgba(63, 185, 80, 0.18); color: #7ee787; border: 1px solid rgba(63, 185, 80, 0.4); }
    .stat-def { background: rgba(210, 153, 34, 0.18); color: #e3b341; border: 1px solid rgba(210, 153, 34, 0.4); }
    .stat-hybrid { background: rgba(247, 120, 186, 0.18); color: #ff9bce; border: 1px solid rgba(247, 120, 186, 0.45); }
    .stat-util { background: rgba(88, 166, 255, 0.18); color: #79c0ff; border: 1px solid rgba(88, 166, 255, 0.4); }
    .prog { color: #adbac7; font-size: 0.86rem; width: 210px; }
    .ratio-cell { width: 245px; }
    .bar-wrap { position: relative; background: #21262d; border-radius: 6px; height: 24px; display: flex; align-items: center; overflow: hidden; }
    .bar { background: linear-gradient(90deg, #6e40c9, #a371f7); height: 100%; border-radius: 6px; }
    .bar-combo { background: linear-gradient(90deg, #b8860b, #f0c45c); }
    .bar-aoe { background: linear-gradient(90deg, #1f6feb, #58a6ff); }
    .pct { position: absolute; right: 8px; font-weight: bold; font-size: 0.82rem; text-shadow: 0 1px 3px #000; }
    .sub-pct { color: #8b949e; font-size: 0.74rem; margin-top: 0.25rem; text-align: right; }
  """
  js_block = """
  let selectedSlot = 'ALL';
  let aoeMode = false;
  let kitView = false;

  function setSlot(slot, btn) {
    selectedSlot = slot;
    for (const b of document.getElementById('slotButtons').children) {
      b.classList.remove('active');
    }
    btn.classList.add('active');
    updateTable();
  }

  function toggleViewMode() {
    kitView = !kitView;
    const btn = document.getElementById('viewModeBtn');
    btn.textContent = kitView ? 'View: Full Damage Kit (P+Q+W+E+R)' : 'View: Individual Abilities';
    btn.classList.toggle('kit-active', kitView);
    document.getElementById('slotButtons').style.display = kitView ? 'none' : 'flex';
    document.getElementById('effectFilter').style.display = kitView ? 'none' : 'inline-block';
    document.getElementById('abilityColHeader').textContent = kitView ? 'Full-Kit Slot Breakdown' : 'Ability & Formula Breakdown';
    updateTable();
  }

  function toggleAoeMode() {
    aoeMode = !aoeMode;
    const btn = document.getElementById('aoeModeBtn');
    btn.textContent = aoeMode ? 'Mode: AoE / Multi-Target Ceiling' : 'Mode: Single-Target Max';
    btn.classList.toggle('aoe-active', aoeMode);
    document.getElementById('ratioColHeader').textContent = aoeMode ? 'AoE / Multi-Target Ratio' : 'Single-Target Ratio';
    updateTable();
  }

  function updateTable() {
    const q = document.getElementById('search').value.toLowerCase();
    const statVal = document.getElementById('statFilter').value;
    const effectVal = document.getElementById('effectFilter').value;
    const tbody = document.getElementById('tbody');
    const rows = Array.from(tbody.rows);

    const isHybridMode = (statVal === 'HYBRID_AD_AP' || statVal === 'HYBRID_ALL');

    rows.sort((a, b) => {
      const valA = parseFloat(aoeMode ? a.dataset.aoe : a.dataset.st) || 0;
      const valB = parseFloat(aoeMode ? b.dataset.aoe : b.dataset.st) || 0;
      return valB - valA;
    });

    let maxVisible = 0;
    for (const tr of rows) {
      tbody.appendChild(tr);
      const isKitRow = (tr.dataset.view === 'kit');
      const matchesView = kitView ? isKitRow : !isKitRow;

      const rowMode = tr.dataset.mode;
      const matchesMode = isHybridMode ? (rowMode === statVal) : (rowMode === 'single_stat');

      const val = parseFloat(aoeMode ? tr.dataset.aoe : tr.dataset.st) || 0;
      const stVal = parseFloat(tr.dataset.st) || 0;
      const statLabel = tr.dataset.stat;

      tr.querySelector('.pct').textContent = `${val}% ${statLabel}`;
      const subEl = tr.querySelector('.sub-pct');
      subEl.textContent = aoeMode ? subEl.dataset.aoeSub : subEl.dataset.stSub;

      const kitComp = tr.querySelector('.kit-breakdown');
      if (kitComp) {
        kitComp.textContent = aoeMode ? kitComp.dataset.aoeComp : kitComp.dataset.stComp;
      }

      const barEl = tr.querySelector('.bar');
      barEl.classList.toggle('bar-aoe', aoeMode && val > stVal);

      const matchesText = tr.dataset.search.includes(q);
      const matchesStat = isHybridMode || (statVal === 'ALL') || (statLabel === statVal);
      const matchesEffect = isKitRow || (effectVal === 'ALL') || (tr.dataset.effect === effectVal);
      const matchesSlot = kitView || (selectedSlot === 'ALL') || (tr.dataset.slot === selectedSlot);
      const show = matchesView && matchesMode && matchesText && matchesStat && matchesEffect && matchesSlot;

      tr.style.display = show ? '' : 'none';
      if (show && val > maxVisible) maxVisible = val;
    }

    let visibleRank = 0;
    for (const tr of rows) {
      if (tr.style.display !== 'none') {
        visibleRank++;
        tr.cells[0].textContent = '#' + visibleRank;
        const val = parseFloat(aoeMode ? tr.dataset.aoe : tr.dataset.st) || 0;
        const pct = maxVisible > 0 ? Math.min(100, (val / maxVisible) * 100) : 0;
        tr.querySelector('.bar').style.width = pct.toFixed(1) + '%';
      }
    }
    const viewText = kitView ? 'Full Damage Kits' : 'Abilities';
    const modeText = aoeMode ? 'AoE / Multi-Target Ceiling' : 'Single-Target Max';
    document.getElementById('countLabel').textContent = `Showing ${visibleRank} ${viewText} (${modeText})`;
  }

  updateTable();
  """

  html_parts = [
      "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\">\n",
      "<title>League of Legends — All Champion Stat Ratios Ranked</title>\n",
      "<style>", css_block, "</style>\n</head>\n<body>\n<div class=\"container\">\n",
      "  <h1>League of Legends — All Scaling Ratios Leaderboard</h1>\n",
      f"  <div class=\"subtitle\" id=\"countLabel\">Showing {len(ranked)} scaling entries</div>\n",
      "  <div class=\"controls\">\n",
      "    <input type=\"text\" id=\"search\" placeholder=\"Search champion, ability, or stat...\" onkeyup=\"updateTable()\">\n",
      "    <select id=\"statFilter\" onchange=\"updateTable()\">", "".join(stat_options_html), "</select>\n",
      "    <select id=\"effectFilter\" onchange=\"updateTable()\">\n",
      "      <option value=\"Damage\">Damage Only</option>\n",
      "      <option value=\"ALL\">All Effect Types</option>\n",
      "      <option value=\"Heal / Shield\">Heal / Shield Only</option>\n",
      "      <option value=\"Utility / Cap\">Utility / Cap Only</option>\n",
      "    </select>\n",
      "    <button class=\"filter-btn kit-btn\" id=\"viewModeBtn\" onclick=\"toggleViewMode()\">View: Individual Abilities</button>\n",
      "    <div class=\"btn-group\" id=\"slotButtons\">\n",
      "      <button class=\"filter-btn active\" onclick=\"setSlot('ALL', this)\">All</button>\n",
      "      <button class=\"filter-btn\" onclick=\"setSlot('P', this)\">P</button>\n",
      "      <button class=\"filter-btn\" onclick=\"setSlot('Q', this)\">Q</button>\n",
      "      <button class=\"filter-btn\" onclick=\"setSlot('W', this)\">W</button>\n",
      "      <button class=\"filter-btn\" onclick=\"setSlot('E', this)\">E</button>\n",
      "      <button class=\"filter-btn\" onclick=\"setSlot('R', this)\">R</button>\n",
      "    </div>\n",
      "    <button class=\"filter-btn mode-btn\" id=\"aoeModeBtn\" onclick=\"toggleAoeMode()\">Mode: Single-Target Max</button>\n",
      "  </div>\n  <table>\n    <thead>\n      <tr>\n",
      "        <th>Rank</th><th>Champion</th>\n",
      "        <th id=\"abilityColHeader\">Ability &amp; Formula Breakdown</th>\n",
      "        <th>Stat</th><th>Primary Rank Scaling</th>\n",
      "        <th id=\"ratioColHeader\">Single-Target Ratio</th>\n",
      "      </tr>\n    </thead>\n    <tbody id=\"tbody\">\n",
      "".join(ability_rows_html),
      "".join(kit_rows_html),
      "    </tbody>\n  </table>\n</div>\n<script>", js_block, "</script>\n</body>\n</html>\n"
  ]

  with open(HTML_PATH, "w", encoding="utf-8") as out:
      out.write("".join(html_parts))

  print(f"Created {HTML_PATH} — double-click it to open in your browser!")
  return HTML_PATH

if __name__ == "__main__":
    build_html()