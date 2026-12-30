# -*- coding: utf-8 -*-
"""
Phase 1 検証（巻単位で進行中）:
 1. 行対応表: 全2,131行・行ID連番・連結復元一致・種別件数
 2. 和訳: 訳了行が行対応表と1対1（未知ID・対象外ID・空訳・改行なし）。完了巻は対象行100%訳了
 3. 校注: ID一意・line_id実在・原文部分文字列が行原文に存在・確度/根拠/訳注あり
 4. 抽出: 参照行ID実在・区分件数一致（解説/抽出_*.json）
 5. GIS対応表: gis_idがplaces.json/areas.json/fang.jsonに実在・区分件数一致（解説/GIS対応表*.json）
使い方: python scripts/validate_phase1.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GIS_DIR = ROOT.parent / "長安志" / "map" / "data"
errors: list[str] = []
checks = 0


def check(cond: bool, msg: str) -> None:
    global checks
    checks += 1
    if not cond:
        errors.append(msg)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src_lines = (ROOT / "原文" / "類編長安志.txt").read_text(encoding="utf-8").splitlines()
    split = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))
    rows = split["rows"]
    ids = [r["line_id"] for r in rows]
    check(len(rows) == len(src_lines) == 2131, f"行数不一致: rows={len(rows)} src={len(src_lines)}")
    check(ids == [f"L{i:04d}" for i in range(1, len(rows) + 1)], "line_id が L0001.. の連番でない")
    check("".join(r["text"] for r in rows) == "".join(src_lines), "行対応表の連結が整形原文と不一致")
    kinds = Counter(r["kind"] for r in rows)
    check(dict(kinds) == {"h2": 11, "prose": 2063, "toc": 41, "map": 2, "meta": 9, "end": 5}, f"kind 件数が想定と異なる: {dict(kinds)}")
    scopes = Counter(r["scope"] for r in rows)
    check(dict(scopes) == {"translate": 2083, "exclude": 48}, f"scope 件数が想定と異なる: {dict(scopes)}")
    check(split["stats"]["total_lines"] == 2131 and split["stats"]["translate_lines"] == 2083, "stats 不一致")
    row_by_id = {r["line_id"]: r for r in rows}

    # 和訳
    tr = json.loads((ROOT / "和訳" / "類編長安志_和訳.json").read_text(encoding="utf-8"))
    trows = tr["rows"]
    tids = [x["line_id"] for x in trows]
    check(len(tids) == len(set(tids)), "和訳に重複 line_id")
    check(all(t in row_by_id for t in tids), "和訳に未知の line_id")
    check(all(row_by_id[t]["scope"] == "translate" for t in tids), "翻訳対象外の行に訳文がある")
    for x in trows:
        r = row_by_id[x["line_id"]]
        check(x["original"] == r["text"], f"{x['line_id']} 原文が行対応表と不一致")
        check(x["volume"] == r["volume"] and x["kind"] == r["kind"], f"{x['line_id']} 巻・種別が不一致")
        check(bool(x["translation"].strip()), f"{x['line_id']} 空訳")
        check("\n" not in x["translation"] and "\r" not in x["translation"], f"{x['line_id']} 訳文に改行")
    pv = tr["stats"]["per_volume"]
    by_label = {p["label"]: p for p in pv}
    check(sum(p["translated_lines"] for p in pv) == len(trows), "巻別訳了行の合計が全体と不一致")
    check(len(trows) == 2083, f"現時点の訳了行が2083ではない: {len(trows)}")
    for label in ("卷首", "卷之一", "卷之二", "卷之三", "卷之四", "卷之五", "卷之六", "卷之七", "卷之八", "卷之九", "卷之十"):
        p = by_label[label]
        check(p["complete"] and p["translated_lines"] == p["translate_target_lines"], f"{label} が未完了")
    for label, target, chars in (("卷首", 7, 3706), ("卷之一", 53, 19981), ("卷之二", 125, 26860), ("卷之三", 109, 24095), ("卷之四", 220, 18047), ("卷之五", 242, 25828), ("卷之六", 331, 22843), ("卷之七", 384, 22394), ("卷之八", 304, 28254), ("卷之九", 198, 27353), ("卷之十", 110, 18557)):
        p = by_label[label]
        check(p["translate_target_lines"] == target, f"{label} の対象行が{target}でない")
        check(p["translation_chars"] == chars, f"{label} の訳文字数が{chars}と異なる（{p['translation_chars']}）")
    check(by_label["卷之一"]["excluded_lines"] == 41, "卷之一の除外行が41でない")
    # 完了巻の全訳了行が実際に存在
    for label in ("卷首", "卷之一", "卷之二", "卷之三", "卷之四", "卷之五", "卷之六", "卷之七", "卷之八", "卷之九", "卷之十"):
        done_ids = {x["line_id"] for x in trows if x["volume"] == "類編長安志" + label}
        need_ids = {r["line_id"] for r in rows if r["volume"] == "類編長安志" + label and r["scope"] == "translate"}
        check(done_ids == need_ids, f"{label} の訳了行集合が対象行集合と一致しない")

    # 校注
    notes = json.loads((ROOT / "原文" / "校注.json").read_text(encoding="utf-8"))["notes"]
    nids = [n["id"] for n in notes]
    check(len(nids) == len(set(nids)), "校注IDが重複")
    for n in notes:
        check(n["line_id"] in row_by_id, f"校注 {n['id']} の line_id が未知: {n['line_id']}")
        if n["line_id"] in row_by_id:
            check(n["original"] in row_by_id[n["line_id"]]["text"], f"校注 {n['id']} の original が行原文にない")
        check(n.get("confidence") in ("高", "中", "低"), f"校注 {n['id']} の確度が不正")
        check(bool(n.get("basis")) and bool(n.get("translation_note")), f"校注 {n['id']} に根拠/訳注なし")
    nc = Counter(n["volume"] for n in notes)
    check(tr["stats"]["notes_total"] == len(notes) == 137, f"校注件数が137でない: {len(notes)}")
    for p in pv:
        check(p["notes"] == nc.get(p["volume"], 0), f"{p['label']} の校注件数が一致しない")
    for label, cnt in (("卷首", 18), ("卷之一", 12), ("卷之二", 42), ("卷之三", 23), ("卷之四", 27), ("卷之五", 9), ("卷之六", 6)):
        check(nc.get("類編長安志" + label, 0) == cnt, f"{label} の校注件数が{cnt}でない")
    nid_set = set(nids)
    for x in trows:
        for nid in x["notes"]:
            check(nid in nid_set, f"{x['line_id']} の校注参照 {nid} が未知")

    # 抽出
    ex_files = sorted((ROOT / "解説").glob("抽出_*.json"))
    check(len(ex_files) == 10, f"抽出ファイルが10件でない: {[f.name for f in ex_files]}")
    ex_by_name = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in ex_files}
    ex1 = ex_by_name.get("抽出_巻首巻一.json")
    ex2 = ex_by_name.get("抽出_巻二.json")
    ex3 = ex_by_name.get("抽出_巻三.json")
    ex4 = ex_by_name.get("抽出_巻四.json")
    ex5 = ex_by_name.get("抽出_巻五.json")
    ex6 = ex_by_name.get("抽出_巻六.json")
    ex7 = ex_by_name.get("抽出_巻七.json")
    ex8 = ex_by_name.get("抽出_巻八.json")
    ex9 = ex_by_name.get("抽出_巻九.json")
    ex10 = ex_by_name.get("抽出_巻十.json")
    check(all(x is not None for x in (ex1, ex2, ex3, ex4, ex5, ex6, ex7, ex8, ex9, ex10)), "抽出ファイル名が想定と異なる")
    expected_cats = {
        "抽出_巻首巻一.json": (85, Counter({"人物": 28, "地名": 19, "施設": 10, "用語": 13, "書名": 15})),
        "抽出_巻二.json": (192, Counter({"坊": 105, "都城": 7, "宮殿": 43, "殿": 29, "樓": 2, "池": 1, "亭": 1, "門": 4})),
        "抽出_巻三.json": (65, Counter({"郊社": 6, "學校": 1, "苑囿": 15, "池沼": 21, "臺榭": 11, "官署": 1, "樓閣": 10})),
        "抽出_巻四.json": (62, Counter({"堂": 12, "宅": 8, "亭": 13, "園": 11, "街": 8, "市": 6, "里": 4})),
        "抽出_巻五.json": (83, Counter({"寺觀": 83})),
        "抽出_巻六.json": (46, Counter({"山": 21, "陂澤": 6, "水": 7, "渠": 12})),
        "抽出_巻七.json": (48, Counter({"橋": 4, "原": 13, "關塞": 5, "鎮": 6, "驛": 6, "堡": 2, "闕": 6, "古跡": 6})),
        "抽出_巻八.json": (175, Counter({"陵": 62, "冢": 5, "墓": 35, "紀異": 32, "辨惑": 19, "數目故事": 22})),
        "抽出_巻九.json": (84, Counter({"勝遊": 41, "華清宮": 31, "雜題": 12})),
        "抽出_巻十.json": (128, Counter({"周秦漢魏": 11, "法帖": 9, "隋唐碑刻": 75, "宋金元": 33})),
    }
    total_ex = 0
    for name, (total, cats_exp) in expected_cats.items():
        ex = ex_by_name.get(name)
        if not ex:
            continue
        items = ex["items"]
        total_ex += len(items)
        check(ex["total"] == len(items) == total, f"{name} の total が {total} でない: {len(items)}")
        cats = Counter(i["category"] for i in items)
        check(cats == cats_exp, f"{name} の区分が想定と異なる: {dict(cats)}")
        for i in items:
            check(bool(i["refs"]) and all(r in row_by_id for r in i["refs"]), f"{name}: {i['name']} の参照行が不正")
            check(bool(i["description"]), f"{name}: {i['name']} の説明が空")
    check(total_ex == 968, f"抽出合計が968でない: {total_ex}")
    # 巻首巻一の名称出現チェック（既存ルール）
    if ex1:
        for i in ex1["items"]:
            key = i["name"].split("（")[0]
            if key not in ("阿房宮", "未央宮", "長樂宮", "太極殿（太極宮）", "含元殿", "興慶宮", "魚藻宮", "摯虞", "陸逞", "咸寧縣"):
                check(any(key[:2] in row_by_id[r]["text"] for r in i["refs"]), f"抽出 {i['name']} が参照行原文に見当たらない")

    # GIS 対応表
    places = json.loads((GIS_DIR / "places.json").read_text(encoding="utf-8"))["places"]
    areas = json.loads((GIS_DIR / "areas.json").read_text(encoding="utf-8"))["areas"]
    fangs = json.loads((GIS_DIR / "fang.json").read_text(encoding="utf-8"))["fangs"]
    check(len(places) == 700, f"GIS places 件数が700でない: {len(places)}")
    check(len(fangs) == 109, f"GIS fang 件数が109でない: {len(fangs)}")
    gis_ids = {p["id"] for p in places} | {a["id"] for a in areas}
    fang_ids = {f["id"] for f in fangs}
    gis_files = sorted((ROOT / "解説").glob("GIS対応表*.json"))
    check(len(gis_files) == 10, f"GIS対応表ファイルが10件でない: {[f.name for f in gis_files]}")
    g1 = json.loads((ROOT / "解説" / "GIS対応表.json").read_text(encoding="utf-8"))
    g2 = json.loads((ROOT / "解説" / "GIS対応表_巻二.json").read_text(encoding="utf-8"))
    g3 = json.loads((ROOT / "解説" / "GIS対応表_巻三.json").read_text(encoding="utf-8"))
    g4 = json.loads((ROOT / "解説" / "GIS対応表_巻四.json").read_text(encoding="utf-8"))
    g5 = json.loads((ROOT / "解説" / "GIS対応表_巻五.json").read_text(encoding="utf-8"))
    g6 = json.loads((ROOT / "解説" / "GIS対応表_巻六.json").read_text(encoding="utf-8"))
    g7 = json.loads((ROOT / "解説" / "GIS対応表_巻七.json").read_text(encoding="utf-8"))
    g8 = json.loads((ROOT / "解説" / "GIS対応表_巻八.json").read_text(encoding="utf-8"))
    g9 = json.loads((ROOT / "解説" / "GIS対応表_巻九.json").read_text(encoding="utf-8"))
    g10 = json.loads((ROOT / "解説" / "GIS対応表_巻十.json").read_text(encoding="utf-8"))
    gc1 = Counter()
    for e in g1["entries"]:
        gc1[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc1) == g1["counts"] == {"対応": 4, "推定同定（要確認）": 2, "未収録": 4}, f"巻首巻一 GIS counts 不一致: {dict(gc1)}")
    gc2 = Counter()
    for e in g2["entries"]:
        gc2[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS2 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録2 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS2 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc2) == g2["counts"] == {"未収録": 61, "推定同定（要確認）": 4, "対応": 22}, f"巻二 GIS counts 不一致: {dict(gc2)}")
    fc2 = Counter()
    for e in g2["fang_entries"]:
        fc2[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS2坊 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録坊 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in fang_ids, f"GIS2坊 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(fc2) == g2["fang_counts"] == {"対応": 76, "未収録": 29}, f"巻二 坊 GIS counts 不一致: {dict(fc2)}")
    gc3 = Counter()
    for e in g3["entries"]:
        gc3[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS3 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録3 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS3 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc3) == g3["counts"] == {"未収録": 55, "推定同定（要確認）": 3, "対応": 7}, f"巻三 GIS counts 不一致: {dict(gc3)}")
    gc4 = Counter()
    for e in g4["entries"]:
        gc4[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS4 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録4 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS4 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc4) == g4["counts"] == {"未収録": 56, "対応": 6}, f"巻四 GIS counts 不一致: {dict(gc4)}")
    gc5 = Counter()
    for e in g5["entries"]:
        gc5[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS5 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録5 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS5 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc5) == g5["counts"] == {"未収録": 41, "対応": 42}, f"巻五 GIS counts 不一致: {dict(gc5)}")
    gc6 = Counter()
    for e in g6["entries"]:
        gc6[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS6 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録6 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS6 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc6) == g6["counts"] == {"未収録": 46}, f"巻六 GIS counts 不一致: {dict(gc6)}")
    gc7 = Counter()
    for e in g7["entries"]:
        gc7[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS7 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録7 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS7 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc7) == g7["counts"] == {"未収録": 48}, f"巻七 GIS counts 不一致: {dict(gc7)}")
    gc8 = Counter()
    for e in g8["entries"]:
        gc8[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS8 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録8 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS8 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc8) == g8["counts"] == {"未収録": 175}, f"巻八 GIS counts 不一致: {dict(gc8)}")
    gc9 = Counter()
    for e in g9["entries"]:
        gc9[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS9 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録9 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS9 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc9) == g9["counts"] == {"未収録": 80, "対応": 4}, f"巻九 GIS counts 不一致: {dict(gc9)}")
    gc10 = Counter()
    for e in g10["entries"]:
        gc10[e["status"]] += 1
        check(all(r in row_by_id for r in e["refs"]), f"GIS10 {e['name']} の参照行が不正")
        if e["status"] == "未収録":
            check(e["gis_id"] == "", f"未収録10 {e['name']} に gis_id がある")
        else:
            check(e["gis_id"] in gis_ids, f"GIS10 {e['name']} の gis_id が実在しない: {e['gis_id']}")
    check(dict(gc10) == g10["counts"] == {"未収録": 128}, f"巻十 GIS counts 不一致: {dict(gc10)}")

    print("=== Phase 1 検証（巻単位・進行中） ===")
    print(f"行対応表: {len(rows)}行（h2 {kinds['h2']} / meta {kinds['meta']} / prose {kinds['prose']} / toc {kinds['toc']} / map {kinds['map']} / end {kinds['end']}）")
    print(f"翻訳対象 {scopes['translate']} 行 / 対象外 {scopes['exclude']} 行")
    print(f"和訳: {len(trows)}行（完了巻 {tr['stats']['complete_volumes']}）／校注 {len(notes)}件")
    print(f"抽出: 合計 {total_ex}項目（巻首巻一 {ex1['total'] if ex1 else 0}・巻二 {ex2['total'] if ex2 else 0}・巻三 {ex3['total'] if ex3 else 0}・巻四 {ex4['total'] if ex4 else 0}・巻五 {ex5['total'] if ex5 else 0}・巻六 {ex6['total'] if ex6 else 0}・巻七 {ex7['total'] if ex7 else 0}・巻八 {ex8['total'] if ex8 else 0}・巻九 {ex9['total'] if ex9 else 0}・巻十 {ex10['total'] if ex10 else 0}）")
    print(f"GIS対応: 巻首巻一 {len(g1['entries'])}件 {dict(gc1)}／巻二 {len(g2['entries'])}件 {dict(gc2)}・坊 {len(g2['fang_entries'])}件 {dict(fc2)}／巻三 {len(g3['entries'])}件 {dict(gc3)}／巻四 {len(g4['entries'])}件 {dict(gc4)}／巻五 {len(g5['entries'])}件 {dict(gc5)}／巻六 {len(g6['entries'])}件 {dict(gc6)}／巻七 {len(g7['entries'])}件 {dict(gc7)}／巻八 {len(g8['entries'])}件 {dict(gc8)}／巻九 {len(g9['entries'])}件 {dict(gc9)}／巻十 {len(g10['entries'])}件 {dict(gc10)}")
    print(f"チェック項目: {checks} / エラー: {len(errors)}")
    for e in errors:
        print(" -", e)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
