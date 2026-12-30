# -*- coding: utf-8 -*-
"""
T2-4: 類編長安志 和訳・解説ページの総合検証スクリプト。

検証項目:
  1. Phase 1 の確定値: 全2,131行・翻訳対象2,083行・対象外48行・訳文237,918字・校注137件・
     抽出968項目・GIS対応893件。行分割の再結合で 原文/類編長安志.txt と一致。
  2. 生成物の整合: 和訳/index.html が現在の入力データから scripts/build_page.py で再生成した内容と一致。
  3. 表示行の照合: index.html の t-row 2,131行（翻訳対象2,083＋対象外48）が原文・和訳と1対1に一致。
     翻訳対象外48行は原文保持のみ。行アンカー id="L0001"〜"L2131"、#L#### リンクの解決。
     括弧の区別（.mama-note/.ocr-supp/.tr-gloss）、校注137件（data-note-id）の表示。
  4. 確定値・表示件数: 巻11・条見出し24・解説カード24枚・カテゴリ集計・GIS導線（各巻見出しにボタン）。
  5. 解説カード: ID一意・カテゴリ・行参照の実在・各巻カードの必須見出し・GIS/抽出の数値根拠。
  6. T2-3 メタ情報: title/description/canonical/OGP/Twitter/license meta、OGP画像1200x630、
     noscript、出典・底本未確定・黄永年点校本・識典古籍OCRの明記、GIS・ポータルリンク、単一HTML。
  7. 旧数値なし: 公開ページ・解説カード・README に中間報告時の旧数値が残らないこと。
  8. 公開範囲: 公開HTMLの href/src が公開許可先のみ。FTP ホワイトリストが index.html と assets/ogp.png
     のみで、宛先が /public_html/hobby/史書/類編長安志、認証情報の直書きがないこと。
     TASKS.md の T1 はチェック済み、T3 は未チェックであること。

使い方: python scripts/validate.py
"""
from __future__ import annotations

import importlib.util
import html as html_mod
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def strip_tags(s: str) -> str:
    return html_mod.unescape(re.sub(r"<[^>]+>", "", s))


def load_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")

    LINE_COUNT = 2131
    TRANSLATE_COUNT = 2083
    EXCLUDE_COUNT = 48
    NOTES_COUNT = 137
    EXTRACT_COUNT = 968
    GIS_TOTAL = 893
    GIS_MATCH = 161
    GIS_INFER = 9
    GIS_NONE = 723
    TRANS_CHARS = 237918
    VOLUME_COUNT = 11
    SECTION_COUNT = 24
    CARD_COUNT = 24
    KIND_COUNTS = Counter({"h2": 11, "meta": 9, "prose": 2063, "toc": 41, "map": 2, "end": 5})
    PER_VOLUME = [
        ("卷首", 9, 7, 7, 3706, 18),
        ("卷之一", 94, 53, 53, 19981, 12),
        ("卷之二", 125, 125, 125, 26860, 42),
        ("卷之三", 109, 109, 109, 24095, 23),
        ("卷之四", 221, 220, 220, 18047, 27),
        ("卷之五", 243, 242, 242, 25828, 9),
        ("卷之六", 332, 331, 331, 22843, 6),
        ("卷之七", 384, 384, 384, 22394, 0),
        ("卷之八", 305, 304, 304, 28254, 0),
        ("卷之九", 199, 198, 198, 27353, 0),
        ("卷之十", 110, 110, 110, 18557, 0),
    ]

    # ------------------------------------------------------------------
    # 1. Phase 1 の確定値・原文照合
    # ------------------------------------------------------------------
    src_lines = (ROOT / "原文" / "類編長安志.txt").read_text(encoding="utf-8").splitlines()
    split = load_json("原文/行対応表.json")
    rows = split["rows"]
    check(len(src_lines) == LINE_COUNT, f"原文行数が{LINE_COUNT}ではない: {len(src_lines)}")
    check(len(rows) == LINE_COUNT, f"行対応表が{LINE_COUNT}行ではない: {len(rows)}")
    check([r["line_id"] for r in rows] == [f"L{i:04d}" for i in range(1, LINE_COUNT + 1)], "行IDが L0001..L2131 の連番でない")
    check([r["text"] for r in rows] == src_lines, "行対応表の原文を連結しても 原文/類編長安志.txt と一致しない")
    check(Counter(r["kind"] for r in rows) == KIND_COUNTS, f"kind内訳が想定と異なる: {dict(Counter(r['kind'] for r in rows))}")
    check(Counter(r["scope"] for r in rows) == Counter({"translate": TRANSLATE_COUNT, "exclude": EXCLUDE_COUNT}),
          f"scope件数が想定と異なる: {dict(Counter(r['scope'] for r in rows))}")
    row_by_id = {r["line_id"]: r for r in rows}
    all_ids = set(row_by_id)

    tr = load_json("和訳/類編長安志_和訳.json")
    trows = tr["rows"]
    check(len(trows) == TRANSLATE_COUNT, f"和訳行数が{TRANSLATE_COUNT}ではない: {len(trows)}")
    check(len({r["line_id"] for r in trows}) == len(trows), "和訳のline_idが重複")
    target_ids = {r["line_id"] for r in rows if r["scope"] == "translate"}
    check({r["line_id"] for r in trows} == target_ids, "和訳の行集合が翻訳対象行集合と一致しない")
    for r in trows:
        src = row_by_id.get(r["line_id"])
        check(src is not None, f"{r['line_id']}: 行対応表にない行")
        if src:
            check(r["original"] == src["text"], f"{r['line_id']}: 和訳JSONの原文が行対応表と不一致")
            check(r["volume"] == src["volume"] and r["kind"] == src["kind"], f"{r['line_id']}: 巻・種別が不一致")
        check(bool((r["translation"] or "").strip()), f"{r['line_id']}: 空訳")
        check("\n" not in (r["translation"] or "") and "\r" not in (r["translation"] or ""), f"{r['line_id']}: 訳文に改行")
    check(tr["stats"]["total_translated_lines"] == TRANSLATE_COUNT, "stats.total_translated_lines 不一致")
    check(tr["stats"]["translation_chars"] == TRANS_CHARS, f"訳文字数が{TRANS_CHARS}ではない: {tr['stats']['translation_chars']}")
    check(tr["stats"]["notes_total"] == NOTES_COUNT, f"校注件数が{NOTES_COUNT}ではない")
    per_vol = {p["label"]: p for p in tr["stats"]["per_volume"]}
    check(len(per_vol) == VOLUME_COUNT, f"巻数が{VOLUME_COUNT}ではない: {len(per_vol)}")
    for label, total, target, translated, chars, notes_n in PER_VOLUME:
        p = per_vol.get(label)
        check(p is not None, f"{label} が stats.per_volume にない")
        if p:
            check(p["lines_total"] == total and p["translate_target_lines"] == target and p["translated_lines"] == translated,
                  f"{label}: 行数が想定と異なる")
            check(p["translation_chars"] == chars, f"{label}: 訳文字数が{chars}と異なる（{p['translation_chars']}）")
            check(p["notes"] == notes_n, f"{label}: 校注件数が{notes_n}と異なる")
            check(p["complete"] and p["remaining_lines"] == 0, f"{label}: 完了していない")

    # 校注
    notes_doc = load_json("原文/校注.json")
    notes = notes_doc["notes"]
    check(len(notes) == NOTES_COUNT, f"校注が{NOTES_COUNT}件ではない: {len(notes)}")
    nids = [n["id"] for n in notes]
    check(len(nids) == len(set(nids)), "校注IDが重複")
    for n in notes:
        check(n["line_id"] in row_by_id, f"校注 {n['id']} の行が未知: {n['line_id']}")
        if n["line_id"] in row_by_id:
            check(n["original"] in row_by_id[n["line_id"]]["text"], f"校注 {n['id']} の original が行原文にない")
        check(n.get("confidence") in ("高", "中", "低"), f"校注 {n['id']} の確度が不正")

    # 抽出一式
    ex_files = sorted((ROOT / "解説").glob("抽出_*.json"))
    check(len(ex_files) == 10, f"抽出ファイルが10件ではない: {[f.name for f in ex_files]}")
    total_ex = 0
    ex_items = []
    for f in ex_files:
        d = json.loads(f.read_text(encoding="utf-8"))
        items = d["items"]
        total_ex += len(items)
        ex_items.extend(items)
        check(d["total"] == len(items), f"{f.name}: total が件数と不一致")
        check(dict(Counter(i["category"] for i in items)) == d.get("counts"), f"{f.name}: counts が区分集計と不一致")
        for i in items:
            check(bool(i["refs"]) and all(r in all_ids for r in i["refs"]), f"{f.name}: {i['name']} の参照行が不正")
    check(total_ex == EXTRACT_COUNT, f"抽出合計が{EXTRACT_COUNT}ではない: {total_ex}")

    # GIS 一式（本表 788 ＋ 坊 105 = 893）
    gis_files = sorted((ROOT / "解説").glob("GIS対応表*.json"))
    check(len(gis_files) == 10, f"GIS対応表ファイルが10件ではない: {[f.name for f in gis_files]}")
    gis_counts = Counter()
    gis_entries = []
    fang_count = 0
    for f in gis_files:
        d = json.loads(f.read_text(encoding="utf-8"))
        for e in d.get("entries", []):
            gis_counts[e["status"]] += 1
            gis_entries.append(e)
            check(all(r in all_ids for r in e["refs"]), f"{f.name}: GIS {e['name']} の参照行が不正")
            if e["status"] == "未収録":
                check(e["gis_id"] == "", f"{f.name}: 未収録 {e['name']} に gis_id がある")
            else:
                check(bool(e["gis_id"]), f"{f.name}: {e['name']} に gis_id がない")
        for e in d.get("fang_entries", []):
            gis_counts[e["status"]] += 1
            fang_count += 1
    check(gis_counts.get("対応", 0) == GIS_MATCH, f"GIS対応数が{GIS_MATCH}ではない: {gis_counts.get('対応', 0)}")
    check(gis_counts.get("推定同定（要確認）", 0) == GIS_INFER, f"GIS推定同定数が{GIS_INFER}ではない")
    check(gis_counts.get("未収録", 0) == GIS_NONE, f"GIS未収録数が{GIS_NONE}ではない")
    check(len(gis_entries) + fang_count == GIS_TOTAL, f"GIS総数が{GIS_TOTAL}ではない: {len(gis_entries) + fang_count}")
    check(len(gis_entries) == 788 and fang_count == 105, f"GIS本表/坊の内訳が想定と異なる: {len(gis_entries)}/{fang_count}")

    # ------------------------------------------------------------------
    # 2. 生成物の整合（再生成一致）
    # ------------------------------------------------------------------
    for rel in ("和訳/index.html", "解説/解説カード.json", "assets/page.css", "assets/custom.css",
                "assets/ogp.png", "LICENSE", "scripts/build_page.py", "scripts/build_cards.py",
                "scripts/build_ogp.py", "scripts/ftp_upload_ruibian.py"):
        check((ROOT / rel).is_file(), f"ファイルが存在しない: {rel}")

    spec = importlib.util.spec_from_file_location("build_page", SCRIPTS / "build_page.py")
    build_page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_page)
    data = build_page.load_data()
    html_text = (ROOT / "和訳" / "index.html").read_text(encoding="utf-8")
    expected_html = build_page.build_html(data)
    check(expected_html == html_text, "和訳/index.html が現在の入力データからの再生成結果と一致しない（scripts/build_page.py を再実行）")

    # ------------------------------------------------------------------
    # 3. 表示行の照合・アンカー・括弧・校注
    # ------------------------------------------------------------------
    markers = list(re.finditer(r'<div id="(L\d{4})" class="t-row[^"]*"', html_text))
    check(len(markers) == LINE_COUNT, f"HTMLの t-row が{LINE_COUNT}行ではない: {len(markers)}")
    nav_pos = html_text.find('<div class="nav-bottom">')
    chunks = []
    for i, m in enumerate(markers):
        start = m.start()
        end = markers[i + 1].start() if i + 1 < len(markers) else nav_pos
        chunks.append((m.group(1), html_text[start:end]))
    check(len(chunks) == len(rows), "rowチャンク数が行数と一致しない")

    trans_rows = 0
    excl_rows = 0
    excl_kinds = Counter()
    for (lid, chunk), src in zip(chunks, rows):
        check(lid == src["line_id"], f"{lid}: rowの順序が一致しない")
        check(f'data-line-id="{lid}"' in chunk, f"{lid}: data-line-id が一致しない")
        m_or = re.search(r'<span class="orig-text">(.*?)</span>', chunk, re.S)
        check(bool(m_or), f"{lid}: 原文表示が見つからない")
        if m_or:
            vis_o = strip_tags(m_or.group(1))
            check(vis_o == src["text"], f"{lid}: 表示原文が行対応表と不一致")
        if src["scope"] == "translate":
            trans_rows += 1
            m_tr = re.search(r'<p class="translation-line"[^>]*>(.*?)</p>', chunk, re.S)
            check(bool(m_tr), f"{lid}: 和訳行が見つからない")
            if m_tr:
                vis = strip_tags(m_tr.group(1))
                tr_row = next(r for r in trows if r["line_id"] == lid)
                check(vis == tr_row["translation"], f"{lid}: 表示和訳が和訳JSONと不一致")
            check("is-excluded" not in chunk.split(">", 1)[0], f"{lid}: 翻訳対象行が is-excluded")
        else:
            excl_rows += 1
            excl_kinds[src["kind"]] += 1
            check("is-excluded" in chunk.split(">", 1)[0], f"{lid}: 翻訳対象外行に is-excluded がない")
            check('class="excluded-badge"' in chunk, f"{lid}: 翻訳対象外バッジがない")
            check('class="translation-line"' not in chunk, f"{lid}: 翻訳対象外行に和訳がある")
            check("is-open" in chunk, f"{lid}: 翻訳対象外行の原文が常時表示になっていない")
    check(trans_rows == TRANSLATE_COUNT, f"HTMLの翻訳行が{TRANSLATE_COUNT}ではない: {trans_rows}")
    check(excl_rows == EXCLUDE_COUNT, f"HTMLの翻訳対象外行が{EXCLUDE_COUNT}ではない: {excl_rows}")
    check(excl_kinds == Counter({"toc": 41, "map": 2, "end": 5}), f"翻訳対象外の内訳が不正: {dict(excl_kinds)}")

    # 行アンカー（#L####）とリンクの解決
    id_set = set(re.findall(r'<div id="(L\d{4})" class="t-row', html_text))
    check(id_set == all_ids, "HTMLの行アンカー id=L#### が全行そろっていない")
    for href_lid in re.findall(r'href="#(L\d{4})"', html_text):
        check(href_lid in all_ids, f"行アンカーリンク #{href_lid} の行が存在しない")
    for jump_lid in re.findall(r'data-jump-line="(L\d{4})"', html_text):
        check(jump_lid in all_ids, f"data-jump-line={jump_lid} の行が存在しない")

    # 括弧の区別（左ペイン内のみ）
    left_start = html_text.find('<section id="pane-left"')
    left_end = html_text.find('<div id="split-resizer"')
    check(left_start != -1 and left_end != -1 and left_start < left_end, "左ペインの範囲が特定できない")
    left_html = html_text[left_start:left_end]
    rows_pos = left_html.find('<div id="L0001"')
    rows_html = left_html[rows_pos:] if rows_pos != -1 else left_html
    bs = build_page.bracket_stats(data["rows"])
    c_mama = len(re.findall(r'<span class="mama-note"', rows_html))
    c_supp = len(re.findall(r'<span class="ocr-supp"', rows_html))
    c_gloss = len(re.findall(r'<span class="tr-gloss"', rows_html))
    check(c_mama == bs["mama"] and c_mama > 0, f"原文ママspan数が一致しない: {c_mama} != {bs['mama']}")
    check(c_supp == bs["supp"] and c_supp > 0, f"OCR補読span数が一致しない: {c_supp} != {bs['supp']}")
    check(c_gloss == bs["gloss"] and c_gloss > 0, f"訳者補足span数が一致しない: {c_gloss} != {bs['gloss']}")
    check("原文の割り注" not in left_html, "原文括弧の旧表示が残っている")

    # 校注の表示（137件すべて）
    note_nodes = re.findall(r'data-note-id="(N\d{3})"', html_text)
    check(len(note_nodes) == NOTES_COUNT, f"HTMLの校注表示が{NOTES_COUNT}件ではない: {len(note_nodes)}")
    check(set(note_nodes) == set(nids), "HTMLの校注IDが校注.jsonと一致しない")
    for nid in nids:
        check(f'id="note-{nid}"' in html_text and f'校注 {nid}' in html_text, f"校注 {nid} の表示がない")

    # ------------------------------------------------------------------
    # 4. 確定値・表示件数・構造
    # ------------------------------------------------------------------
    volume_blocks = re.findall(r'<section class="volume-block" data-volume="([^"]+)"', html_text)
    check(volume_blocks == build_page.VOLUME_LABELS, f"巻ブロックが11巻そろっていない: {volume_blocks}")
    check(len(build_page.SECTION_STARTS) == SECTION_COUNT, f"条見出し定義が{SECTION_COUNT}ではない")
    toc_links = re.findall(r'class="toc-chapter-link" href="#(L\d{4})"', html_text)
    check(len(toc_links) == VOLUME_COUNT, f"目次の巻リンクが{VOLUME_COUNT}ではない: {len(toc_links)}")
    toc_sec_links = re.findall(r'class="toc-subs">(.*?)</span>', html_text, re.S)
    sec_link_count = sum(len(re.findall(r'data-jump-line="L\d{4}"', s)) for s in toc_sec_links)
    check(sec_link_count == SECTION_COUNT, f"目次の条見出しリンクが{SECTION_COUNT}ではない: {sec_link_count}")
    sel = re.search(r'<select id="year-jump-select".*?</select>', html_text, re.S)
    check(bool(sel) and len(re.findall(r'<option value="L\d{4}"', sel.group(0))) >= VOLUME_COUNT + SECTION_COUNT,
          "移動セレクトの選択肢が巻＋条見出し分に足りない")
    check('id="volume-select"' in html_text and 'id="volume-prev"' in html_text and 'id="volume-next"' in html_text,
          "巻切替UIがない")
    check('id="novel-font-range"' in html_text and 'data-mode="left"' in html_text and 'data-mode="right"' in html_text,
          "文字サイズ・表示モード切替UIがない")
    check('data-filter="volume"' in html_text and 'id="btn-sync-toggle"' in html_text, "カード絞り込み・追従UIがない")
    check('id="card-source"' in html_text and 'href="#card-source"' in html_text, "出典カードへのアンカーがない")

    # 各巻見出し行にGIS導線（ボタン）があること
    for lid in ("L0001", "L0010", "L0104", "L0229", "L0338", "L0559", "L0802",
                "L1134", "L1518", "L1823", "L2022"):
        m = re.search(rf'<div id="{lid}" class="t-row[^"]*"', html_text)
        check(bool(m), f"巻見出し行 {lid} が見つからない")
    gis_btn_total = len(re.findall(r'class="gis-link-btn"', html_text))
    check(gis_btn_total >= VOLUME_COUNT + 30, f"GISリンクボタンが少なすぎる: {gis_btn_total}")

    # ------------------------------------------------------------------
    # 5. 解説カード
    # ------------------------------------------------------------------
    cards_doc = load_json("解説/解説カード.json")
    cards = cards_doc["cards"]
    check(len(cards) == CARD_COUNT, f"解説カードが{CARD_COUNT}枚ではない: {len(cards)}")
    ids = [c["id"] for c in cards]
    check(len(ids) == len(set(ids)), "解説カードIDが重複")
    cats = {c["key"] for c in cards_doc["categories"]}
    cat_counts = Counter(c["category"] for c in cards)
    check(cat_counts == Counter({"volume": 11, "overview": 3, "relation": 1, "geography": 2,
                                 "history": 1, "people": 1, "glossary": 3, "source": 2}),
          f"解説カードのカテゴリ集計が想定と異なる: {dict(cat_counts)}")
    check(cat_counts["volume"] == VOLUME_COUNT, "巻別カードが11枚ではない")
    for c in cards:
        check(c["category"] in cats, f"{c['id']}: 未知のカテゴリ {c['category']}")
        check(bool(c.get("title")) and bool(c.get("body_html")), f"{c['id']}: title/body が空")
        for lid in re.findall(r'data-jump-line="(L\d{4})"', c["body_html"]):
            check(lid in all_ids, f"{c['id']}: 実在しない行参照 {lid}")
        if c["category"] == "volume":
            for word in ("概要", "『長安志』との関係", "地理・抽出項目・GIS", "変遷", "人物・用語", "出典"):
                check(f'class="card-subhead">{word}</h4>' in c["body_html"], f"{c['id']}: 見出し「{word}」がない")
    vol_cards = [c for c in cards if c["category"] == "volume"]
    check(len(vol_cards) == VOLUME_COUNT, "巻別カード数が一致しない")
    for c, lb in zip(vol_cards, build_page.VOLUME_LABELS):
        check(c["id"].startswith("vol-"), f"{c['id']}: 巻別カードIDが vol- でない")
        check(bool(c.get("row_range")), f"{c['id']}: row_range がない")
    card_blob = json.dumps(cards_doc, ensure_ascii=False)
    for needle in ("968", "893", "推定同定（要確認）", "要確認"):
        check(needle in card_blob, f"解説カードに {needle} の記載がない")
    check("GIS対応 総数" in card_blob and "893件（本表788・坊105）" in card_blob, "GIS総数の根拠表記がない")
    check("161件（本表85・坊76）" in card_blob and "9件（本表のみ）" in card_blob and "723件（本表694・坊29）" in card_blob,
          "GIS内訳の根拠表記がない")
    for total in (85, 192, 65, 62, 83, 46, 48, 175, 84, 128):
        check(f"抽出 <strong>{total}項目</strong>" in card_blob, f"巻別カードに抽出{total}項目の記載がない")
    check("推定同定（要確認）9件" in card_blob, "推定同定9件のカードがない")
    check("黄永年点校本" in card_blob and "底本未確定" in card_blob, "出典カードに底本情報がない")

    card_nodes = re.findall(r'<section class="comm-card" data-cat="([a-z]+)" data-card-id="([a-z0-9-]+)"', html_text)
    check(len(card_nodes) == CARD_COUNT, f"HTMLの解説カードが{CARD_COUNT}枚ではない: {len(card_nodes)}")
    check(len(set(cid for _, cid in card_nodes)) == CARD_COUNT, "HTMLの解説カードIDが重複")
    check(Counter(cat for cat, _ in card_nodes) == cat_counts, "HTMLのカードカテゴリ集計がJSONと一致しない")
    check("data-row-range=" in html_text, "HTMLにカード追従用の data-row-range がない")
    check(html_text.count("data-row-range=") == VOLUME_COUNT, f"data-row-range が巻別カード{VOLUME_COUNT}枚分ではない")

    # ------------------------------------------------------------------
    # 6. T2-3 メタ情報
    # ------------------------------------------------------------------
    check("<title>類編長安志 和訳・解説" in html_text, "title が不正")
    check('<meta name="description"' in html_text and "2,083行" in html_text and f"{TRANS_CHARS:,}字" in html_text, "description の確定値がない")
    check('<link rel="canonical" href="https://aki-asahi.com/hobby/史書/類編長安志/index.html">' in html_text, "canonical が不正")
    check('<meta property="og:image" content="https://aki-asahi.com/hobby/史書/類編長安志/assets/ogp.png">' in html_text, "og:image が不正")
    check('<meta name="twitter:card" content="summary_large_image">' in html_text, "twitter:card が無い")
    check('<meta name="license" content="CC BY-SA 4.0（和訳・解説。原文: 識典古籍OCR・暫定底本・底本未確定）">' in html_text, "license meta が不正")
    check('<noscript>' in html_text and 'noscript-banner' in html_text, "noscript が無い")
    check("底本" in html_text and "未確定" in html_text, "底本未確定の明記がない")
    check("黄永年点校本" in html_text, "黄永年点校本の明記がない")
    check("識典古籍" in html_text and "CADAL02086789" in html_text, "識典古籍OCRの出典表記がない")
    check("CC BY-SA 4.0" in html_text, "CC BY-SA の明記がない")
    check('href="../史書.html"' in html_text, "ポータルへのリンクがない")
    check('href="../長安志/map/index.html"' in html_text, "唐長安ミクロGISへのリンクがない")
    check("翻訳対象外" in html_text and "48行" in html_text, "翻訳対象外48行の明記がない")
    check("<link rel=\"stylesheet\"" not in html_text, "外部CSSを読み込んでいる")
    check("<script src=" not in html_text, "外部JSを読み込んでいる")
    check("<img " not in html_text, "外部画像を読み込んでいる")
    check("<style>" in html_text and "<script>" in html_text, "CSS/JSが内蔵されていない")
    for bad in ("<iframe", "url(http", "javascript:"):
        check(bad not in html_text, f"HTMLに不適切な参照を含む: {bad}")
    ogp = ROOT / "assets" / "ogp.png"
    if ogp.is_file():
        b = ogp.read_bytes()
        check(b[:8] == b"\x89PNG\r\n\x1a\n", "ogp.png が PNG ではない")
        w, h = struct.unpack(">II", b[16:24])
        check((w, h) == (1200, 630), f"ogp.png のサイズが1200x630ではない: {w}x{h}")
    else:
        errors.append("ogp.png が無い")

    # ------------------------------------------------------------------
    # 7. 旧数値なし・確定値の記載
    # ------------------------------------------------------------------
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    public_scan = {"和訳/index.html": html_text, "解説/解説カード.json": card_blob}
    for name, text in public_scan.items():
        for old in ("1,973", "1,775", "1,471", "1,087", "11,969", "10,834", "8,911", "7,176",
                    "840 項目", "840項目", "756 項目", "756項目", "581 項目", "581項目", "533 項目", "533項目",
                    "進行中", "未着手", "TBD", "TODO", "（仮）"):
            check(old not in text, f"[旧数値] {name}: 旧表記が残る: {old}")
    for old in ("進行中", "未着手", "1,973", "1,775", "1,471", "1,087"):
        check(old not in readme, f"[旧数値] README.md: 旧表記が残る: {old}")
    for needle in ("2,083", f"{TRANS_CHARS:,}", "968", "893", "137"):
        check(needle in readme, f"README に確定値 {needle} の記載がない")
    check("2,131" in html_text and "2,083" in html_text and f"{TRANS_CHARS:,}" in html_text, "HTMLに確定値がない")
    check("校注137件" in html_text or "校注137" in html_text or "校注 137" in html_text, "HTMLに校注137件の表記がない")
    check("抽出968項目" in html_text, "HTMLに抽出968項目の表記がない")
    check("GIS対応893件" in html_text, "HTMLにGIS対応893件の表記がない")

    # ------------------------------------------------------------------
    # 8. 公開範囲・FTPホワイトリスト・TASKS
    # ------------------------------------------------------------------
    allowed_href_prefixes = (
        "#", "../史書.html", "../長安志/map/index.html",
        "https://www.shidianguji.com/zh/book/CADAL02086789",
        "https://creativecommons.org/licenses/by-sa/4.0/",
        "https://aki-asahi.com/hobby/史書/類編長安志/index.html",
    )
    bad_links = []
    for m in re.finditer(r'(?:href|src)="([^"]*)"', html_text):
        url = html_mod.unescape(m.group(1))
        if url.startswith(allowed_href_prefixes):
            continue
        bad_links.append(url)
    check(not bad_links, f"公開HTMLに許可外の href/src がある: {sorted(set(bad_links))[:10]}")
    check("file://" not in html_text and "C:\\" not in html_text and "file:/" not in html_text, "公開HTMLにローカルパス/file URLが含まれる")
    for forbidden in ("scripts/", "原文/類編長安志", "行対応表.json", "解説カード.json", "類編長安志_和訳.json", "校注.json"):
        if re.search(r'(?:href|src)="[^"]*' + re.escape(forbidden), html_text):
            errors.append(f"[公開範囲] 公開HTMLが非公開ファイルを参照: {forbidden}")
    check(".json" not in "".join(bad_links), "公開HTMLに .json へのリンクがある")

    spec2 = importlib.util.spec_from_file_location("ftp_upload_ruibian", SCRIPTS / "ftp_upload_ruibian.py")
    ftp_mod = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(ftp_mod)
    check(ftp_mod.REMOTE_ROOT == "/public_html/hobby/史書/類編長安志", f"FTP宛先が不一致: {ftp_mod.REMOTE_ROOT}")
    wl = {name: (local, remote) for name, local, remote in ftp_mod.WHITELIST}
    check(set(wl) == {"index.html", "ogp.png"}, f"FTPホワイトリストが index.html と ogp.png のみではない: {sorted(wl)}")
    for name, (local, remote) in wl.items():
        check(local in ("和訳/index.html", "assets/ogp.png"), f"FTPホワイトリストのローカルパスが公開物以外: {name} -> {local}")
        check({"index.html": "index.html", "ogp.png": "assets/ogp.png"}.get(name) == remote, f"FTPリモート相対パスが不正: {name} -> {remote}")
        check(".." not in remote and not remote.startswith("/"), f"FTPリモートパスが不正: {remote}")
        check((ROOT / local).is_file(), f"FTPホワイトリストのローカルファイルがない: {local}")
    check(set(ftp_mod.DEFAULT_TARGETS) == set(wl), "FTP既定対象がホワイトリストと一致しない")
    check("src/" not in ftp_mod.REMOTE_ROOT and ".." not in ftp_mod.REMOTE_ROOT, "FTP宛先に .. が含まれる")
    ftp_src = (SCRIPTS / "ftp_upload_ruibian.py").read_text(encoding="utf-8")
    check("--dry-run" in ftp_src and "dry_run" in ftp_src and "get_ftp_connection()" in ftp_src, "FTPスクリプトに dry-run 実装がない")
    check(not re.search(r'FTP_PASS\s*=\s*[\'"][^\'"]+[\'"]', ftp_src), "FTPスクリプトにパスワードの直書きがある")
    check(not re.search(r"print\([^\n]*(?:password|FTP_PASS|FTP_USER|FTP_HOST)\b", ftp_src), "FTPスクリプトが認証情報を出力している")
    check(not re.search(r'FTP_PASS\s*=\s*[\'"][^\'"]+[\'"]', (SCRIPTS / "validate.py").read_text(encoding="utf-8")),
          "検証スクリプトに認証情報の直書きがある")

    tasks = (ROOT / "TASKS.md").read_text(encoding="utf-8")
    t1_lines = [l for l in tasks.splitlines() if re.match(r"^- \[[ x]\] T1-\d", l)]
    check(len(t1_lines) == 3 and all(l.startswith("- [x]") for l in t1_lines),
          f"TASKS.md の T1-1〜T1-3 がチェック済みではない: {sum(1 for l in t1_lines if l.startswith('- [x]'))}/3")
    t2_lines = [l for l in tasks.splitlines() if re.match(r"^- \[[ x]\] T2-\d", l)]
    check(len(t2_lines) == 4, f"TASKS.md に T2 行が4つない: {len(t2_lines)}")
    t3_lines = [l for l in tasks.splitlines() if re.match(r"^- \[[ x]\] T3-\d", l)]
    check(len(t3_lines) == 3 and all(l.startswith("- [ ]") for l in t3_lines), "TASKS.md の T3 が未チェックではない")

    # ------------------------------------------------------------------
    # 出力
    # ------------------------------------------------------------------
    print("=== Phase 2 総合検証（類編長安志） ===")
    print(f"原文: {len(src_lines)}行（行分割: {len(rows)}行・再結合 {'一致' if [r['text'] for r in rows] == src_lines else '不一致'}）")
    print(f"和訳: {len(trows)}行（翻訳対象{TRANSLATE_COUNT}／対象外{EXCLUDE_COUNT}）・{tr['stats']['translation_chars']:,}字")
    print(f"HTML: {len(html_text):,}文字 / t-row {len(markers)}行（翻訳{trans_rows}・対象外{excl_rows}）")
    print(f"括弧: 原文ママ {c_mama}・OCR補読 {c_supp}・訳者補足 {c_gloss}／校注 {len(note_nodes)}件")
    print(f"巻: {len(volume_blocks)}・条見出し: {sec_link_count}・GISボタン: {gis_btn_total}")
    print(f"解説カード: {len(card_nodes)}枚 {dict(Counter(cat for cat, _ in card_nodes))}")
    print(f"抽出: {total_ex}項目・GIS: {len(gis_entries)+fang_count}件（本表{len(gis_entries)}・坊{fang_count}）{dict(gis_counts)}")
    print(f"OGP画像: {ogp.stat().st_size if ogp.is_file() else 0:,} bytes / 1200x630")
    print(f"FTPホワイトリスト: {sorted(wl)} -> {ftp_mod.REMOTE_ROOT}")
    print(f"TASKS: T1 {sum(1 for l in t1_lines if l.startswith('- [x]'))}/3 チェック済み・T2 {sum(1 for l in t2_lines if l.startswith('- [x]'))}/4・T3 未チェック")
    print(f"エラー数: {len(errors)}")
    for e in errors[:60]:
        print("  ERROR:", e)
    if len(errors) > 60:
        print(f"  ... 他 {len(errors) - 60} 件")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
