# -*- coding: utf-8 -*-
"""
T2-1 / T2-3: 和訳/index.html（類編長安志 和訳・解説ページ）を生成する。

- 左ペイン: 全2,131行（翻訳対象2,083行＋翻訳対象外48行）を巻ごとに表示。
  行クリックで原文・校注（137件）を表示。行ID（#L0001〜#L2131）を行アンカーとする。
- 右ペイン: 解説カード24枚（巻別11・概要3・『長安志』との関係1・地理GIS2・変遷1・人物1・用語地名3・出典校注2）。
- 文字サイズ調整・表示モード切替・巻切替・条見出し移動・カード絞り込み・行→カード追従。
- CSS/JSは内蔵した単一HTML。OGP/Twitter/canonical/noscript/ライセンス表記を含む。

入力:
  原文/行対応表.json, 原文/校注.json, 和訳/類編長安志_和訳.json,
  解説/解説カード.json, 解説/GIS対応表*.json, assets/page.css, assets/custom.css
出力:
  和訳/index.html

使い方: python scripts/build_page.py
"""
from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "和訳" / "index.html"

SITE_BASE = "https://aki-asahi.com/hobby/史書/類編長安志/"
CANONICAL = SITE_BASE + "index.html"
OGP_IMAGE = SITE_BASE + "assets/ogp.png"
PORTAL = "../史書.html"
GIS = "../長安志/map/index.html"

VOLUME_LABELS = ["卷首", "卷之一", "卷之二", "卷之三", "卷之四", "卷之五",
                 "卷之六", "卷之七", "卷之八", "卷之九", "卷之十"]
VOLUME_FULL = {"卷首": "類編長安志卷首", "卷之一": "類編長安志卷之一", "卷之二": "類編長安志卷之二",
               "卷之三": "類編長安志卷之三", "卷之四": "類編長安志卷之四", "卷之五": "類編長安志卷之五",
               "卷之六": "類編長安志卷之六", "卷之七": "類編長安志卷之七", "卷之八": "類編長安志卷之八",
               "卷之九": "類編長安志卷之九", "卷之十": "類編長安志卷之十"}
GIS_FILES = {
    "卷首": "GIS対応表.json", "卷之一": "GIS対応表.json",
    "卷之二": "GIS対応表_巻二.json", "卷之三": "GIS対応表_巻三.json", "卷之四": "GIS対応表_巻四.json",
    "卷之五": "GIS対応表_巻五.json", "卷之六": "GIS対応表_巻六.json", "卷之七": "GIS対応表_巻七.json",
    "卷之八": "GIS対応表_巻八.json", "卷之九": "GIS対応表_巻九.json", "卷之十": "GIS対応表_巻十.json",
}

# 巻内の条見出し（原文の見出し行。目次とGIS導線の区切りに使う）
SECTION_STARTS = [
    ("L0231", "圓丘郊社"), ("L0522", "街市里第"), ("L0561", "寺觀"), ("L0752", "廟祠"),
    ("L0981", "川谷"), ("L1018", "泉渠"), ("L1102", "陂澤"), ("L1126", "潭泊"),
    ("L1136", "橋渡"), ("L1171", "原"), ("L1202", "關塞"), ("L1222", "鎮聚"),
    ("L1259", "堡寨"), ("L1269", "驛郵"), ("L1314", "坡坂"), ("L1334", "堆堰"),
    ("L1348", "故城闕"), ("L1519", "山陵冢墓"), ("L1678", "紀異"), ("L1747", "辨惑"),
    ("L1784", "數目故事"), ("L1825", "勝遊"), ("L1957", "華清宮"), ("L1997", "雜題附"),
]

EXCLUDED_LABEL = {
    "toc": "目録・證題（原文保持のみ）",
    "map": "州県図ラベル（OCR崩壊・原文保持のみ）",
    "end": "巻末題記（原文保持のみ）",
}


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def line_to_idx(lid: str) -> int:
    return int(lid[1:]) - 1


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 括弧・補読の表示
# ---------------------------------------------------------------------------
def wrap_translation(text: str) -> str:
    """訳文：〔原文ママ〕→ mama-note、その他の〔…〕→ ocr-supp、（）→ tr-gloss。"""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "〔":
            j = text.find("〕", i + 1)
            if j != -1:
                inner = text[i:j + 1]
                cls = "mama-note" if "原文ママ" in inner else "ocr-supp"
                title = "原文ママ（OCR原文のまま）" if cls == "mama-note" else "訳者によるOCR補読・推定"
                out.append(f'<span class="{cls}" title="{title}">{html.escape(inner, quote=False)}</span>')
                i = j + 1
                continue
        elif ch == "（":
            j = text.find("）", i + 1)
            if j != -1:
                inner = text[i:j + 1]
                out.append(f'<span class="tr-gloss" title="訳者による補足">{html.escape(inner, quote=False)}</span>')
                i = j + 1
                continue
        out.append(html.escape(ch, quote=False))
        i += 1
    return "".join(out)


def wrap_original(text: str) -> str:
    return html.escape(text, quote=False)


def bracket_stats(rows: list[dict]) -> dict:
    mama = supp = gloss = 0
    for r in rows:
        tr = r.get("translation") or ""
        mama += len(re.findall(r"〔[^〕]*原文ママ[^〕]*〕", tr))
        all_k = len(re.findall(r"〔[^〕]*〕", tr))
        supp += all_k - len(re.findall(r"〔[^〕]*原文ママ[^〕]*〕", tr))
        gloss += len(re.findall(r"（[^）]*）", tr))
    return {"mama": mama, "supp": supp, "gloss": gloss}


# ---------------------------------------------------------------------------
# 読み込み
# ---------------------------------------------------------------------------
def load_data() -> dict:
    d = {}
    split = load_json(ROOT / "原文" / "行対応表.json")
    tr = load_json(ROOT / "和訳" / "類編長安志_和訳.json")
    tr_map = {r["line_id"]: r for r in tr["rows"]}
    notes = load_json(ROOT / "原文" / "校注.json")["notes"]
    notes_by_line: dict[str, list[dict]] = {}
    for n in notes:
        notes_by_line.setdefault(n["line_id"], []).append(n)

    rows = []
    for r in split["rows"]:
        t = tr_map.get(r["line_id"])
        rows.append({
            "line_id": r["line_id"],
            "volume": r["volume"],
            "volume_label": r["volume"].replace("類編長安志", ""),
            "para_no": r["para_no"],
            "kind": r["kind"],
            "scope": r["scope"],
            "original": r["text"],
            "translation": t["translation"] if t else None,
            "source_hint": t.get("source_hint", "") if t else "",
        })
    d["rows"] = rows
    d["split"] = split
    d["tr"] = tr
    d["notes"] = notes
    d["notes_by_line"] = notes_by_line
    d["cards"] = load_json(ROOT / "解説" / "解説カード.json")
    d["page_css"] = (ROOT / "assets" / "page.css").read_text(encoding="utf-8")
    d["custom_css"] = (ROOT / "assets" / "custom.css").read_text(encoding="utf-8")

    # GIS 統合（本表エントリのみ。坊は卷之二の要約に使う）
    gis = {"entries": [], "fang": []}
    ranges = {}
    for p in tr["stats"]["per_volume"]:
        ranges[p["label"]] = (int(p["first_line_id"][1:]), int(p["last_line_id"][1:]))

    def vol_of_ref(lid: str):
        num = int(lid[1:])
        for lb, (a, b) in ranges.items():
            if a <= num <= b:
                return lb
        return None

    seen = set()
    for label in VOLUME_LABELS:
        fn = GIS_FILES[label]
        if fn in seen:
            continue
        seen.add(fn)
        g = load_json(ROOT / "解説" / fn)
        for e in g.get("entries", []):
            rec = dict(e)
            if label == "卷首":
                v = "卷之一"
            else:
                v = None
                for r in e.get("refs", []):
                    v = vol_of_ref(r)
                    if v:
                        break
                if v is None:
                    v = label
            rec["_vol"] = v
            gis["entries"].append(rec)
        for e in g.get("fang_entries", []):
            rec = dict(e)
            rec["_vol"] = "卷之二"
            gis["fang"].append(rec)
    d["gis"] = gis
    d["volume_ranges"] = ranges
    return d


# ---------------------------------------------------------------------------
# 本文（左ペイン）
# ---------------------------------------------------------------------------
def note_html(n: dict) -> str:
    conf = f'（確度: {esc(n.get("confidence", ""))}）' if n.get("confidence") else ""
    return (
        f'<div class="note-line" id="note-{esc(n["id"])}" data-note-id="{esc(n["id"])}">'
        f'<span class="note-id">校注 {esc(n["id"])}</span>'
        f'<span class="note-type">{esc(n.get("type", ""))}</span>'
        f'<span class="note-reading">読み: {esc(n.get("reading", ""))}</span>'
        f'<br><span class="note-basis">根拠: {esc(n.get("basis", ""))} {conf}</span>'
        f'<br><span class="note-basis">訳注: {esc(n.get("translation_note", ""))}</span>'
        '</div>'
    )


def gis_strip(items: list[dict], note_text: str = "") -> str:
    """GIS対応・推定のボタン列。items は {name, gis_id, status}。"""
    if not items:
        return ""
    parts = ['<div class="gis-strip">']
    if note_text:
        parts.append(f'<span class="gis-meta">{esc(note_text)}</span>')
    for e in items[:14]:
        name = esc(e["name"])
        gid = esc(e.get("gis_id", ""))
        extra = "（推定・要確認）" if e.get("status") == "推定同定（要確認）" else ""
        parts.append(
            f'<a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener" '
            f'title="唐長安ミクロGIS {gid}">{name}{extra} ↗</a>'
        )
    if len(items) > 14:
        parts.append(f'<span class="gis-meta">ほか {len(items)-14} 件（解説カード参照）</span>')
    parts.append("</div>")
    return "".join(parts)


def render_volume_block(vol_label: str, rows: list[dict], data: dict) -> str:
    parts = [f'<section class="volume-block" data-volume="{esc(vol_label)}" id="vol-{VOLUME_LABELS.index(vol_label)+1}">']
    gis_by_vol: dict[str, list[dict]] = {}
    for e in data["gis"]["entries"]:
        if e["status"] in ("対応", "推定同定（要確認）"):
            gis_by_vol.setdefault(e["_vol"], []).append(e)
    fang_m = sum(1 for e in data["gis"]["fang"] if e["status"] == "対応")
    fang_n = sum(1 for e in data["gis"]["fang"] if e["status"] == "未収録")

    # 条見出しの行番号
    sec_starts = {lid: label for lid, label in SECTION_STARTS}
    sec_list = [(int(lid[1:]), lid, label) for lid, label in SECTION_STARTS]

    for r in rows:
        lid = r["line_id"]
        idx = line_to_idx(lid)
        kind = r["kind"]
        scope = r["scope"]
        classes = ["t-row"]
        if kind == "h2":
            classes += ["is-heading", "is-section-title", "is-volume-title"]
        elif kind == "meta":
            classes += ["is-meta"]
        elif scope == "exclude":
            classes += ["is-excluded"]
        else:
            classes += ["is-prose"]
        attrs = [
            f'id="{lid}"',
            f'class="{" ".join(classes)}"',
            f'data-row-idx="{idx}"',
            f'data-line-id="{lid}"',
            f'data-kind="{kind}"',
            f'data-scope="{scope}"',
            f'data-volume="{esc(vol_label)}"',
        ]
        if lid in sec_starts:
            attrs.append(f'data-section-start="{esc(sec_starts[lid])}"')

        extra = ""
        if kind == "h2":
            vol_items = gis_by_vol.get(vol_label, [])
            note_text = (f"唐長安ミクロGIS：本巻の対応 {sum(1 for e in vol_items if e['status']=='対応')}件・"
                         f"推定 {sum(1 for e in vol_items if e['status']=='推定同定（要確認）')}件（要確認）")
            if vol_label == "卷之二":
                note_text += f"／坊105件中 対応{fang_m}・未収録{fang_n}"
            strip = gis_strip(vol_items, note_text)
            if not strip:
                strip = (f'<div class="gis-strip"><span class="gis-meta">唐長安ミクロGIS：本巻に対応する既存施設なし</span>'
                         f'<a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISを開く ↗</a></div>')
            extra += strip
        elif lid in sec_starts:
            # この条の範囲（次の条見出しまたは巻末まで）の GIS 対応を集める
            start_num = int(lid[1:])
            end_num = data["volume_ranges"][vol_label][1]
            for s_num, _s_lid, _s_label in sec_list:
                if s_num > start_num and s_num <= end_num:
                    end_num = min(end_num, s_num - 1)
            in_range = []
            for e in gis_by_vol.get(vol_label, []):
                for ref in e.get("refs", []):
                    if start_num <= int(ref[1:]) <= end_num:
                        in_range.append(e)
                        break
            if in_range:
                extra += gis_strip(in_range, f"条「{sec_starts[lid]}」のGIS：{len(in_range)}件")

        if scope == "translate":
            trans_html = wrap_translation(r["translation"] or "")
            orig_html = wrap_original(r["original"])
            notes = data["notes_by_line"].get(lid, [])
            note_html_all = "".join(note_html(n) for n in notes)
            parts.append(
                f'<div {" ".join(attrs)}>'
                + extra
                + f'<p class="translation-line" tabindex="0" role="button" aria-expanded="false">{trans_html}</p>'
                + '<div class="original-inline"><span class="orig-label">原文</span>'
                + f'<span class="orig-text">{orig_html}</span>'
                + note_html_all
                + "</div>"
                + "</div>"
            )
        else:
            badge = EXCLUDED_LABEL.get(kind, "翻訳対象外（原文保持のみ）")
            parts.append(
                f'<div {" ".join(attrs)}>'
                + extra
                + f'<div class="excluded-head"><span class="excluded-badge">翻訳対象外・原文保持のみ</span>'
                + f'<span class="excluded-reason">{esc(badge)}</span></div>'
                + '<div class="original-inline is-open"><span class="orig-label">原文</span>'
                + f'<span class="orig-text">{wrap_original(r["original"])}</span>'
                + "</div>"
                + "</div>"
            )
    parts.append("</section>")
    return "\n".join(parts)


def build_toc(data: dict) -> str:
    rows_by_vol: dict[str, list[dict]] = {}
    for r in data["rows"]:
        rows_by_vol.setdefault(r["volume_label"], []).append(r)
    sec_by_vol: dict[str, list[tuple[str, str]]] = {}
    for lid, label in SECTION_STARTS:
        vol = next(r["volume_label"] for r in data["rows"] if r["line_id"] == lid)
        sec_by_vol.setdefault(vol, []).append((lid, label))

    line_count = len(data["rows"])
    total_target = sum(1 for r in data["rows"] if r["scope"] == "translate")
    parts = [
        '<details class="toc-details" id="toc" open>',
        f'<summary>目次（全11巻・全{line_count:,}行／翻訳対象{total_target:,}行）</summary>',
        '<div class="toc-inner">',
        '<ol class="toc-chapters">',
    ]
    for vol in VOLUME_LABELS:
        vr = rows_by_vol[vol]
        first, last = vr[0]["line_id"], vr[-1]["line_id"]
        label = f"{vol}（{vr[0]['original']}）" if vol == "卷首" else vol
        parts.append("<li>")
        parts.append('<div class="toc-chapter-row">')
        parts.append(f'<a class="toc-chapter-link" href="#{first}" data-jump-line="{first}">{esc(label)}</a>')
        parts.append(f'<span class="toc-count">{len(vr)}行（{first}–{last}）</span>')
        parts.append("</div>")
        secs = sec_by_vol.get(vol, [])
        if secs:
            parts.append('<div class="toc-section-row"><span class="toc-sub-label">条見出し</span><span class="toc-subs">')
            for lid, slabel in secs:
                parts.append(f'<a href="#{lid}" data-jump-line="{lid}">{esc(slabel)}</a>')
            parts.append("</span></div>")
        parts.append("</li>")
    parts.append("</ol></div></details>")
    return "\n".join(parts)


def build_select_options(data: dict) -> str:
    rows_by_vol: dict[str, list[dict]] = {}
    for r in data["rows"]:
        rows_by_vol.setdefault(r["volume_label"], []).append(r)
    opts = ['<option value="">巻・条見出しへ移動…</option>', '<optgroup label="巻">']
    for vol in VOLUME_LABELS:
        vr = rows_by_vol[vol]
        opts.append(f'<option value="{vr[0]["line_id"]}" data-target-volume="{esc(vol)}">{esc(vol)}（{len(vr)}行）</option>')
    opts.append("</optgroup>")
    # 条見出しを巻ごとにグループ化
    sec_by_vol: dict[str, list[tuple[str, str]]] = {}
    for lid, label in SECTION_STARTS:
        vol = next(r["volume_label"] for r in data["rows"] if r["line_id"] == lid)
        sec_by_vol.setdefault(vol, []).append((lid, label))
    for vol in VOLUME_LABELS:
        if vol in sec_by_vol:
            opts.append(f'<optgroup label="{esc(vol)} の条見出し">')
            for lid, label in sec_by_vol[vol]:
                opts.append(f'<option value="{lid}" data-target-volume="{esc(vol)}">{esc(label)}（{lid}）</option>')
            opts.append("</optgroup>")
    return "\n".join(opts)


def build_volume_nav(data: dict) -> str:
    rows_by_vol: dict[str, list[dict]] = {}
    for r in data["rows"]:
        rows_by_vol.setdefault(r["volume_label"], []).append(r)
    opts = []
    for i, vol in enumerate(VOLUME_LABELS):
        vr = rows_by_vol[vol]
        opts.append(f'<option value="{esc(vol)}">{esc(vol)}（全{len(vr)}行）</option>')
    return (
        '<div class="volume-nav" id="volume-nav">'
        '<label for="volume-select">表示巻</label>'
        '<select id="volume-select" aria-label="表示する巻を選択">' + "".join(opts) + '</select>'
        '<button type="button" id="volume-prev">← 前の巻</button>'
        '<button type="button" id="volume-next">次の巻 →</button>'
        '<span class="volume-status" id="volume-status"></span>'
        '</div>'
    )


# ---------------------------------------------------------------------------
# 解説（右ペイン）
# ---------------------------------------------------------------------------
def render_cards(data: dict) -> str:
    cards_doc = data["cards"]
    cat_meta = {c["key"]: c for c in cards_doc["categories"]}
    parts: list[str] = []
    for c in cards_doc["cards"]:
        cat = c["category"]
        css = cat_meta.get(cat, {}).get("css", "cat-intro")
        attrs = [f'class="comm-card"', f'data-cat="{esc(cat)}"', f'data-card-id="{esc(c["id"])}"',
                 f'id="card-{esc(c["id"])}"']
        if c.get("row_range"):
            a, b = line_to_idx(c["row_range"][0]), line_to_idx(c["row_range"][1])
            attrs.append(f'data-row-range="{a}-{b}"')
        body = c.get("body_html", "")
        foot = ""
        if c.get("foot"):
            btns = "".join(
                f'<button type="button" class="jump-text-btn" data-jump-line="{esc(f["line"])}">{esc(f["label"])} ↗</button>'
                for f in c["foot"] if f.get("line")
            )
            foot = f'<div class="comm-card-foot">{btns}</div>'
        parts.append(
            f'<section {" ".join(attrs)}>'
            f'<div class="comm-card-head"><span class="comm-cat-badge {css}">{esc(c.get("badge", ""))}</span>'
            f'<h3 class="comm-card-title">{esc(c["title"])}</h3></div>'
            f'<div class="comm-card-body">{body}</div>{foot}</section>'
        )
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# JavaScript
# ---------------------------------------------------------------------------
MAIN_JS = r"""
(function() {
  function init() {
    var body = document.body;
    var VOLS = Array.prototype.slice.call(document.querySelectorAll('.volume-block'));
    var VOL_LABELS = VOLS.map(function(b) { return b.getAttribute('data-volume'); });
    var volSelect = document.getElementById('volume-select');
    var volPrev = document.getElementById('volume-prev');
    var volNext = document.getElementById('volume-next');
    var volStatus = document.getElementById('volume-status');
    var viewed = false;
    var currentVol = null;

    function rowsInVol(vol) {
      var b = VOLS.find(function(x) { return x.getAttribute('data-volume') === vol; });
      return b ? b.querySelectorAll('.t-row').length : 0;
    }
    function showVolume(vol, opts) {
      opts = opts || {};
      if (VOL_LABELS.indexOf(vol) === -1) vol = VOL_LABELS[0];
      currentVol = vol;
      body.classList.add('is-volume-mode');
      VOLS.forEach(function(b) {
        b.classList.toggle('is-active', b.getAttribute('data-volume') === vol);
      });
      if (volSelect) volSelect.value = vol;
      if (volStatus) volStatus.textContent = '表示中: ' + vol + '（全' + rowsInVol(vol) + '行）';
      try { localStorage.setItem('ruibianVolume', vol); } catch (e) {}
      if (!opts.noScroll) {
        var active = VOLS.find(function(x) { return x.getAttribute('data-volume') === vol; });
        if (active) active.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
      if (!opts.noHash) {
        var active = VOLS.find(function(x) { return x.getAttribute('data-volume') === vol; });
        if (active) {
          var first = active.querySelector('.t-row');
          if (first) { try { history.replaceState(null, '', '#' + first.getAttribute('data-line-id')); } catch (e) {} }
        }
      }
    }
    function volOfRow(el) {
      var block = el && el.closest ? el.closest('.volume-block') : null;
      return block ? block.getAttribute('data-volume') : null;
    }
    function revealRow(el, smooth) {
      if (!el) return;
      var vol = volOfRow(el);
      if (vol && vol !== currentVol) showVolume(vol, { noScroll: true, noHash: true });
      el.scrollIntoView({ behavior: smooth === false ? 'auto' : 'smooth', block: 'center' });
    }
    function jumpToLine(lid) {
      if (!lid) return;
      var el = document.getElementById(lid);
      if (!el) return;
      if (el.classList.contains('t-row')) {
        revealRow(el, true);
        document.querySelectorAll('.t-row.is-jump-highlight').forEach(function(x) { x.classList.remove('is-jump-highlight'); });
        void el.offsetWidth;
        el.classList.add('is-jump-highlight');
        setTimeout(function() { el.classList.remove('is-jump-highlight'); }, 2200);
        try { history.replaceState(null, '', '#' + lid); } catch (e) {}
      }
    }

    if (volSelect) {
      volSelect.addEventListener('change', function() {
        showVolume(volSelect.value, {});
      });
    }
    if (volPrev) volPrev.addEventListener('click', function() {
      var i = VOL_LABELS.indexOf(currentVol);
      if (i > 0) showVolume(VOL_LABELS[i - 1], {});
    });
    if (volNext) volNext.addEventListener('click', function() {
      var i = VOL_LABELS.indexOf(currentVol);
      if (i >= 0 && i < VOL_LABELS.length - 1) showVolume(VOL_LABELS[i + 1], {});
    });

    // 初期表示: URL の #L#### を優先、なければ保存巻、なければ卷首
    var initialHash = (window.location.hash || '').replace('#', '');
    var initialSaved = null;
    try { initialSaved = localStorage.getItem('ruibianVolume'); } catch (e) {}
    if (initialHash && document.getElementById(initialHash) && document.getElementById(initialHash).classList.contains('t-row')) {
      var target = document.getElementById(initialHash);
      var v = volOfRow(target);
      showVolume(v, { noScroll: true, noHash: true });
      revealRow(target, false);
    } else {
      var startVol = (initialSaved && VOL_LABELS.indexOf(initialSaved) !== -1) ? initialSaved : VOL_LABELS[0];
      showVolume(startVol, { noScroll: true });
    }
    window.addEventListener('hashchange', function() {
      var lid = (window.location.hash || '').replace('#', '');
      if (lid && document.getElementById(lid)) jumpToLine(lid);
    });

    // ---- 行クリックで原文表示 ----
    var rows = Array.prototype.slice.call(document.querySelectorAll('.t-row'));
    rows.forEach(function(row) {
      var p = row.querySelector('.translation-line');
      var box = row.querySelector('.original-inline');
      if (!p || !box) return;
      p.addEventListener('click', function(e) {
        if (e.target && e.target.closest && e.target.closest('a, button')) return;
        var open = box.classList.contains('is-open');
        document.querySelectorAll('.original-inline.is-open').forEach(function(x) {
          if (!x.closest('.is-excluded')) x.classList.remove('is-open');
        });
        document.querySelectorAll('.translation-line.is-active').forEach(function(x) {
          x.classList.remove('is-active'); x.setAttribute('aria-expanded', 'false');
        });
        if (!open) {
          box.classList.add('is-open');
          p.classList.add('is-active');
          p.setAttribute('aria-expanded', 'true');
        }
      });
      p.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); p.click(); }
      });
    });

    // ---- 文字サイズ ----
    var range = document.getElementById('novel-font-range');
    var minus = document.getElementById('novel-font-minus');
    var plus = document.getElementById('novel-font-plus');
    if (range && minus && plus) {
      var FONT_KEY = 'ruibianHtmlFontPct';
      var MIN = 80, MAX = 140, STEP = 5;
      var applyFont = function(pct) {
        pct = Math.round(pct / STEP) * STEP;
        if (pct < MIN) pct = MIN;
        if (pct > MAX) pct = MAX;
        range.value = String(pct);
        document.documentElement.style.fontSize = pct + '%';
        try { localStorage.setItem(FONT_KEY, String(pct)); } catch (e) {}
      };
      var savedFont = parseInt(localStorage.getItem(FONT_KEY), 10);
      applyFont((!isNaN(savedFont) && savedFont >= MIN && savedFont <= MAX) ? savedFont : 100);
      range.addEventListener('input', function() { applyFont(parseInt(range.value, 10)); });
      minus.addEventListener('click', function() { applyFont(parseInt(range.value, 10) - STEP); });
      plus.addEventListener('click', function() { applyFont(parseInt(range.value, 10) + STEP); });
    }

    // ---- 表示モード（左右分割・本文のみ・解説のみ） ----
    var modeBtns = document.querySelectorAll('[data-mode]');
    var paneLeft = document.getElementById('pane-left');
    var paneRight = document.getElementById('pane-right');
    var paneLeftBody = paneLeft ? paneLeft.querySelector('.pane-body') : null;
    var paneRightBody = paneRight ? paneRight.querySelector('.pane-body') : null;
    var resizer = document.getElementById('split-resizer');
    var workspace = document.querySelector('.split-workspace');
    var syncBtn = document.getElementById('btn-sync-toggle');
    var jumpSelect = document.getElementById('year-jump-select');
    var MODE_KEY = 'ruibianViewMode';
    var currentMode = 'split';
    var syncEnabled = true;

    function setViewMode(mode) {
      if (mode !== 'left' && mode !== 'split' && mode !== 'right') mode = 'split';
      currentMode = mode;
      body.classList.remove('mode-left', 'mode-split', 'mode-right');
      body.classList.add('mode-' + mode);
      modeBtns.forEach(function(btn) {
        var m = btn.getAttribute('data-mode');
        var active = (m === mode);
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      try { localStorage.setItem(MODE_KEY, mode); } catch (e) {}
    }
    modeBtns.forEach(function(btn) {
      btn.addEventListener('click', function() { setViewMode(btn.getAttribute('data-mode')); });
    });
    document.querySelectorAll('[data-set-mode]').forEach(function(btn) {
      btn.addEventListener('click', function() { setViewMode(btn.getAttribute('data-set-mode')); });
    });
    try {
      var savedMode = localStorage.getItem(MODE_KEY);
      setViewMode((savedMode === 'left' || savedMode === 'split' || savedMode === 'right') ? savedMode : 'split');
    } catch (e) { setViewMode('split'); }

    if (resizer && paneLeft && workspace) {
      var dragging = false;
      resizer.addEventListener('mousedown', function(e) {
        if (currentMode !== 'split') return;
        dragging = true;
        resizer.classList.add('is-dragging');
        e.preventDefault();
      });
      document.addEventListener('mousemove', function(e) {
        if (!dragging) return;
        var rect = workspace.getBoundingClientRect();
        if (rect.width <= 0) return;
        var pct = ((e.clientX - rect.left) / rect.width) * 100;
        if (pct < 25) pct = 25;
        if (pct > 75) pct = 75;
        paneLeft.style.flex = '0 0 ' + pct.toFixed(2) + '%';
      });
      document.addEventListener('mouseup', function() {
        if (!dragging) return;
        dragging = false;
        resizer.classList.remove('is-dragging');
      });
      resizer.addEventListener('dblclick', function() { paneLeft.style.flex = '0 0 50%'; });
    }

    if (syncBtn) {
      syncBtn.addEventListener('click', function() {
        syncEnabled = !syncEnabled;
        syncBtn.classList.toggle('is-on', syncEnabled);
        syncBtn.setAttribute('aria-pressed', syncEnabled ? 'true' : 'false');
        syncBtn.textContent = syncEnabled ? '追従ON' : '追従OFF';
      });
    }

    // ---- 解説カテゴリの絞り込み ----
    var filterBtns = Array.prototype.slice.call(document.querySelectorAll('.comm-filter-btn'));
    var cards = Array.prototype.slice.call(document.querySelectorAll('.comm-card'));
    var countEl = document.getElementById('comm-filter-count');
    var totalCards = cards.length;
    var activeFilter = 'all';
    var catCounts = {};
    cards.forEach(function(c) {
      var cat = c.getAttribute('data-cat') || 'other';
      catCounts[cat] = (catCounts[cat] || 0) + 1;
    });
    filterBtns.forEach(function(btn) {
      var f = btn.getAttribute('data-filter');
      var baseLabel = btn.getAttribute('data-label') || btn.textContent;
      btn.setAttribute('data-label', baseLabel);
      var n = (f === 'all') ? totalCards : (catCounts[f] || 0);
      btn.textContent = baseLabel + ' (' + n + ')';
    });
    function applyFilter(cat) {
      activeFilter = cat;
      var visible = 0;
      cards.forEach(function(card) {
        var match = (cat === 'all') || (card.getAttribute('data-cat') === cat);
        card.classList.toggle('is-hidden', !match);
        if (match) visible += 1;
      });
      filterBtns.forEach(function(btn) {
        btn.classList.toggle('is-active', btn.getAttribute('data-filter') === cat);
      });
      if (countEl) {
        var suffix = (activeFilter === 'all') ? '' : '（' + (catCounts[cat] || 0) + '件を表示）';
        countEl.textContent = '表示: ' + visible + ' / 全 ' + totalCards + ' 枚' + suffix;
      }
    }
    filterBtns.forEach(function(btn) {
      btn.addEventListener('click', function() { applyFilter(btn.getAttribute('data-filter') || 'all'); });
    });
    applyFilter('all');

    // ---- 行・解説へのジャンプ ----
    document.addEventListener('click', function(e) {
      var lineBtn = e.target && e.target.closest ? e.target.closest('[data-jump-line]') : null;
      if (lineBtn) {
        e.preventDefault();
        jumpToLine(lineBtn.getAttribute('data-jump-line'));
        return;
      }
      var jumpBtn = e.target && e.target.closest ? e.target.closest('[data-jump-row]') : null;
      if (jumpBtn) {
        e.preventDefault();
        var el = document.getElementById(jumpBtn.getAttribute('data-jump-row'));
        if (el) revealRow(el, true);
      }
    });
    if (jumpSelect) {
      jumpSelect.addEventListener('change', function() {
        var v = jumpSelect.value;
        if (v !== '') {
          jumpToLine(v);
          jumpSelect.selectedIndex = 0;
        }
      });
    }

    // 本文行クリック → 右の巻別解説カードへ追従
    if (paneLeftBody) {
      paneLeftBody.addEventListener('click', function(e) {
        if (!syncEnabled || currentMode !== 'split') return;
        var rowEl = e.target && e.target.closest ? e.target.closest('.t-row') : null;
        if (!rowEl) return;
        var idx = parseInt(rowEl.getAttribute('data-row-idx'), 10);
        if (isNaN(idx)) return;
        var matched = null;
        for (var i = 0; i < cards.length; i++) {
          var rng = cards[i].getAttribute('data-row-range');
          if (!rng) continue;
          var parts = rng.split('-');
          if (parts.length !== 2) continue;
          var s = parseInt(parts[0], 10), en = parseInt(parts[1], 10);
          if (!isNaN(s) && !isNaN(en) && idx >= s && idx <= en) { matched = cards[i]; break; }
        }
        if (matched) {
          if (matched.classList.contains('is-hidden') && activeFilter !== 'all') applyFilter('all');
          cards.forEach(function(c) { c.classList.remove('is-synced'); });
          matched.classList.add('is-synced');
          if (paneRightBody) matched.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
      });
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
"""

DUAL_LINK_JS = r"""
(function() {
  try {
    if (decodeURIComponent(window.location.pathname).indexOf('/和訳/') !== -1) {
      var map = {
        'portal-back-link': '../../史書.html',
        'portal-link-card': '../../史書.html',
        'gis-link': '../../長安志/map/index.html',
        'gis-link-card': '../../長安志/map/index.html',
        'gis-link-card2': '../../長安志/map/index.html',
        'gis-link-bottom': '../../長安志/map/index.html'
      };
      Object.keys(map).forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.setAttribute('href', map[id]);
      });
    }
  } catch (e) {}
})();
"""


# ---------------------------------------------------------------------------
# ページ全体
# ---------------------------------------------------------------------------
def build_html(data: dict) -> str:
    rows = data["rows"]
    assert len(rows) == 2131, len(rows)
    cards_doc = data["cards"]
    total_cards = len(cards_doc["cards"])
    line_count = len(rows)
    translate_count = sum(1 for r in rows if r["scope"] == "translate")
    exclude_count = line_count - translate_count
    specific_chars = data["tr"]["stats"]["translation_chars"]
    notes_count = len(data["notes"])
    bstats = bracket_stats(rows)

    rows_by_vol: dict[str, list[dict]] = {}
    for r in rows:
        rows_by_vol.setdefault(r["volume_label"], []).append(r)
    vol_html = "\n".join(render_volume_block(vol, rows_by_vol[vol], data) for vol in VOLUME_LABELS)

    toc_html = build_toc(data)
    select_opts = build_select_options(data)
    volume_nav = build_volume_nav(data)
    cards_html = render_cards(data)

    filter_btns = ['<button type="button" class="comm-filter-btn is-active" data-filter="all">すべて</button>']
    for c in cards_doc["categories"]:
        if c["key"] == "all":
            continue
        filter_btns.append(
            f'<button type="button" class="comm-filter-btn" data-filter="{esc(c["key"])}">{esc(c["label"])}</button>'
        )
    filter_html = "\n".join(filter_btns)

    banner = cards_doc["banner"]
    banner_html = (
        '<div class="comm-intro-banner">'
        f'<div class="comm-intro-banner-badge">{esc(banner["badge"])}</div>'
        f'<h2 class="comm-intro-banner-title">{esc(banner["title"])}</h2>'
        f'<p class="comm-intro-banner-desc">{esc(banner["desc"])}</p>'
        '<div class="banner-legend">'
        '<span class="legend-item"><span class="ev-badge ev-source">原文根拠</span>原文・行に明記</span>'
        '<span class="legend-item"><span class="ev-badge ev-other">他史料</span>『長安志』『三輔黄圖』・GISなど</span>'
        '<span class="legend-item"><span class="ev-badge ev-infer">推定</span>推定同定（要確認）・通説</span>'
        '<span class="legend-item"><span class="ev-badge ev-note">未詳・校注</span>異同・欠字・同定未確定</span>'
        '</div>'
        '</div>'
    )

    title = "類編長安志 和訳・解説（元・駱天驤／元貞2年・1296年）"
    desc = (
        "元・駱天驤『類編長安志』（全10巻＋卷首、1296年）の現代日本語訳と解説。宋敏求『長安志』を類編し宋金元まで補った長安の地誌を"
        f"原文1行＝和訳1行で示し、原文2,131行・翻訳対象2,083行・訳文{specific_chars:,}字・校注{notes_count}件・抽出968項目・GIS対応893件を収録。"
        "底本は識典古籍OCR（暫定・底本未確定）。"
    )
    css = data["page_css"] + "\n/* === 類編長安志 追加スタイル === */\n" + data["custom_css"]
    assert "</style" not in css.lower()

    head = f"""<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="license" content="CC BY-SA 4.0（和訳・解説。原文: 識典古籍OCR・暫定底本・底本未確定）">
    <link rel="canonical" href="{CANONICAL}">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{CANONICAL}">
    <meta property="og:image" content="{OGP_IMAGE}">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:site_name" content="史書 和訳・解説">
    <meta property="og:locale" content="ja_JP">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="twitter:image" content="{OGP_IMAGE}">
    <style>
{css}
    </style>
</head>
<body class="has-commentary mode-split">
<noscript>
    <style>
        .original-inline {{ display: block !important; }}
        .comm-filter-bar {{ display: none; }}
        .toc-details {{ display: none; }}
        .volume-nav {{ display: none; }}
    </style>
    <div class="noscript-banner">JavaScriptを無効にしています。和訳本文・原文・校注・解説カードはすべてHTMLに含まれており読めます。原文は各行の下に常時表示されます。行クリックでの開閉・文字サイズ調整・表示モード切替・巻切替はご利用いただけません。翻訳対象外48行（目録・證題41行・州県図ラベル2行・巻末題記5行）は原文保持のみです。</div>
</noscript>
    <header class="app-header">
        <div class="header-main">
            <div class="header-title-block">
                <div class="header-kicker">元・駱天驤『類編長安志』 和訳・解説</div>
                <div class="header-title-row">
                    <h1 class="header-book-title">類編長安志 和訳・解説</h1>
                    <span class="header-period-badge">元（元貞2年・1296年）長安の類編地誌</span>
                </div>
            </div>
            <div class="view-mode-group" role="group" aria-label="表示レイアウト切替">
                <button type="button" id="btn-mode-left" class="view-mode-btn" data-mode="left" aria-pressed="false" title="左ページ（本文）だけを表示">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="2" y="2.5" width="12" height="11" rx="1.5"/><line x1="4.5" y1="6" x2="11.5" y2="6"/><line x1="4.5" y1="8.5" x2="11.5" y2="8.5"/><line x1="4.5" y1="11" x2="9" y2="11"/></svg>
                    <span>本文のみ</span>
                </button>
                <button type="button" id="btn-mode-split" class="view-mode-btn is-active" data-mode="split" aria-pressed="true" title="左右分割（本文と解説を並べて表示）">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="1.5"/><line x1="8" y1="2.5" x2="8" y2="13.5"/><line x1="3.5" y1="6" x2="6" y2="6"/><line x1="3.5" y1="8.5" x2="6" y2="8.5"/><line x1="10" y1="6" x2="12.5" y2="6"/><line x1="10" y1="8.5" x2="12.5" y2="8.5"/></svg>
                    <span>左右分割</span>
                </button>
                <button type="button" id="btn-mode-right" class="view-mode-btn" data-mode="right" aria-pressed="false" title="右ページ（解説ページ）だけを表示">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="2" y="2.5" width="12" height="11" rx="1.5"/><circle cx="5.2" cy="6" r="1" fill="currentColor" stroke="none"/><line x1="7.5" y1="6" x2="12" y2="6"/><circle cx="5.2" cy="9" r="1" fill="currentColor" stroke="none"/><line x1="7.5" y1="9" x2="12" y2="9"/><line x1="4.5" y1="11.5" x2="11" y2="11.5"/></svg>
                    <span>解説のみ</span>
                </button>
            </div>
        </div>
        <div class="header-sub">
            <div class="breadcrumb"><a id="portal-back-link" href="{PORTAL}">← 史書ポータルへ戻る</a> ｜ <a href="#toc">目次</a> ｜ <a id="gis-link" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGIS ↗</a> ｜ <a href="#card-source">出典・ライセンス</a></div>
            <div aria-label="文字サイズ" class="header-font-tools" role="toolbar">
                <span class="font-toolbar-label">文字サイズ</span>
                <button aria-label="文字を小さく" id="novel-font-minus" type="button">A−</button>
                <input aria-label="文字サイズのスライダー" id="novel-font-range" max="140" min="80" step="5" type="range" value="100"/>
                <button aria-label="文字を大きく" id="novel-font-plus" type="button">A＋</button>
            </div>
        </div>
    </header>
    <main class="split-workspace">
        <section id="pane-left" class="split-pane pane-left" aria-label="本文（和訳）">
            <div class="pane-header">
                <span class="pane-title">本文（和訳・行クリックで原文表示）</span>
                <div class="pane-controls">
                    <select id="year-jump-select" class="pane-select" aria-label="巻・条見出しへ移動">
{select_opts}
                    </select>
                    <button type="button" class="pane-mini-btn only-in-split" data-set-mode="left" title="本文だけを大きく表示">本文のみ</button>
                    <button type="button" class="pane-mini-btn only-in-single" data-set-mode="split" title="左右分割に戻す">左右分割に戻す</button>
                </div>
            </div>
            <div class="pane-body">
                <div class="container-inner">
                    <div class="work-header">
                        <p class="work-kicker">元・駱天驤 纂編／元・薛延年 校正／全10巻＋卷首、元貞2年（1296）</p>
                        <h1>類編長安志</h1>
                        <h2 class="chapter-title">長安の類編地誌——原文1行＝和訳1行（全{line_count:,}行・翻訳対象{translate_count:,}行・対象外{exclude_count}行）</h2>
                        {volume_nav}
                        {toc_html}
                        <div class="display-legend">
                            <div class="legend-row">
                                <span class="legend-item"><span class="mama-note">〔原文ママ〕</span>＝OCR原文のまま</span>
                                <span class="legend-item"><span class="ocr-supp">〔　〕</span>＝訳者によるOCR補読・推定</span>
                                <span class="legend-item"><span class="tr-gloss">（　）</span>＝訳者による補足</span>
                                <span class="legend-item"><span class="note-id">校注</span>＝校注{notes_count}件（行クリックで原文下に表示）</span>
                                <span class="legend-item"><span class="excluded-badge">翻訳対象外</span>＝目録・證題41行・州県図2行・巻末題記5行は原文保持のみ</span>
                            </div>
                            <div>行をクリックすると原文と校注が開きます。巻は「表示巻」で切り替え、URLの <code>#L####</code> で各行へ直接移動できます。地図対応は各巻・条見出しのボタンから唐長安ミクロGISへ。</div>
                        </div>
                    </div>
{vol_html}
                    <div class="nav-bottom"><a href="#toc">↑ 目次へ</a><a id="gis-link-bottom" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISへ ↗</a><a href="#card-source">出典・ライセンス</a></div>
                    <div class="footer">※ 本資料はAIによる翻訳を含みます。正確な内容については原文をご参照ください。<br>
出典：識典古籍『類編長安志』CADAL02086789（機械OCR・暫定底本／底本は未確定）。標準的な底本は黄永年点校本（中華書局1990／三秦出版社2006／中華書局2025）とされるが未入手のため未使用。利用条件は未確認のため出典を明記して使用しています。詳細は右の解説「<a href="#card-source">出典・底本・ライセンス</a>」をご覧ください。</div>
                </div>
            </div>
        </section>
        <div id="split-resizer" class="split-resizer" role="separator" aria-orientation="vertical" aria-label="左右パネルの幅を調整" title="ドラッグで幅を調整（ダブルクリックで50:50に戻す）"></div>
        <section id="pane-right" class="split-pane pane-right" aria-label="初学者向け解説">
            <div class="pane-header">
                <span class="pane-title">解説（巻別・概要・『長安志』との関係・地理・変遷・人物・用語・出典）</span>
                <div class="pane-controls">
                    <button type="button" id="btn-sync-toggle" class="pane-mini-btn is-on" aria-pressed="true" title="本文の行をクリックしたときに該当する解説へ自動スクロール">追従ON</button>
                    <button type="button" class="pane-mini-btn only-in-split" data-set-mode="right" title="解説だけを大きく表示">解説のみ</button>
                    <button type="button" class="pane-mini-btn only-in-single" data-set-mode="split" title="左右分割に戻す">左右分割に戻す</button>
                    <button type="button" class="pane-mini-btn" data-set-mode="left" title="本文のみ表示に戻す">× 本文のみに戻す</button>
                </div>
            </div>
            <div class="comm-filter-bar" role="region" aria-label="解説カテゴリ絞り込み">
                <div class="comm-filter-pills">
{filter_html}
                </div>
                <div id="comm-filter-count" class="comm-filter-count">表示: {total_cards} / 全 {total_cards} 枚</div>
            </div>
            <div class="pane-body">
                <div class="commentary-inner">
{banner_html}
{cards_html}
                </div>
            </div>
        </section>
    </main>
    <script>
{MAIN_JS}
    </script>
    <script>
{DUAL_LINK_JS}
    </script>
</body>
</html>
"""
    return head


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = load_data()
    html_text = build_html(data)
    OUT.write_text(html_text, encoding="utf-8", newline="\n")
    bs = bracket_stats(data["rows"])
    print(f"生成: {OUT}（{len(html_text):,} 文字）")
    print(f"行: {len(data['rows'])}（翻訳対象 {sum(1 for r in data['rows'] if r['scope']=='translate')} / 対象外 {sum(1 for r in data['rows'] if r['scope']=='exclude')}）")
    print(f"巻: {len(VOLUME_LABELS)} / 条見出し: {len(SECTION_STARTS)} / 校注: {len(data['notes'])}件（{len(data['notes_by_line'])}行） / 解説カード: {len(data['cards']['cards'])}枚")
    print(f"括弧: 原文ママ {bs['mama']}・OCR補読 {bs['supp']}・訳者補足（ ）{bs['gloss']}")
    print("HTML内 span:", "mama-note", len(re.findall(r'<span class="mama-note"', html_text)),
          "/ ocr-supp", len(re.findall(r'<span class="ocr-supp"', html_text)),
          "/ tr-gloss", len(re.findall(r'<span class="tr-gloss"', html_text)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
