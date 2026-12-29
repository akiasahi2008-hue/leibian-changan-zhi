# -*- coding: utf-8 -*-
"""
Phase 0 検証:
  1. 生データ（原文/raw/shidianguji_CADAL02086789.json）の全11章が存在すること
  2. 整形原文（原文/類編長安志.txt）の行数・見出し数・段落数・字数が source_meta.json と一致すること
  3. 生データの全文字（見出し直後の読点4箇所を除く）が整形原文に過不足なく残っていること
  4. source_meta.json に「底本未確定」と底本候補が記録されていること
  5. 長安志比較データ（原文/comparison_changanzhi.json）が存在し、数値が妥当な範囲であること
  6. README.md に主要な確定値が記載されていること
エラーが0件なら終了コード0。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "原文" / "raw" / "shidianguji_CADAL02086789.json"
TXT = BASE / "原文" / "類編長安志.txt"
META = BASE / "原文" / "source_meta.json"
CMP = BASE / "原文" / "comparison_changanzhi.json"
README = BASE / "README.md"
OCR_NOTE = BASE / "原文" / "校注_OCR疑義.md"

TITLES = [
    "類編長安志卷首",
    "類編長安志卷之一",
    "類編長安志卷之二",
    "類編長安志卷之三",
    "類編長安志卷之四",
    "類編長安志卷之五",
    "類編長安志卷之六",
    "類編長安志卷之七",
    "類編長安志卷之八",
    "類編長安志卷之九",
    "類編長安志卷之十",
]
HAN_RE = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003134f]"
)
errors: list[str] = []
checks = 0


def check(cond: bool, msg: str) -> None:
    global checks
    checks += 1
    if not cond:
        errors.append(msg)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    check(RAW.exists(), f"生データなし: {RAW}")
    check(TXT.exists(), f"整形原文なし: {TXT}")
    check(META.exists(), f"source_meta.json なし: {META}")
    check(CMP.exists(), f"比較データなし: {CMP}")
    check(README.exists(), f"README.md なし: {README}")
    check(OCR_NOTE.exists(), f"校注メモなし: {OCR_NOTE}")
    if errors:
        for e in errors:
            print("ERROR:", e)
        return 1

    raw = json.loads(RAW.read_text(encoding="utf-8"))
    meta = json.loads(META.read_text(encoding="utf-8"))
    cmp_data = json.loads(CMP.read_text(encoding="utf-8"))
    lines = TXT.read_text(encoding="utf-8").splitlines()
    readme = README.read_text(encoding="utf-8")

    # 1. 生データ: 11章
    check(len(raw) == 11, f"生データ章数が11ではない: {len(raw)}")
    for title in TITLES:
        pass

    # 2. 行数・見出し・段落・字数
    stats = meta["stats"]
    check(len(lines) == stats["line_count_total"], f"行数不一致: file={len(lines)} meta={stats['line_count_total']}")
    # 巻末に単独行で置かれた「類編長安志卷之X」（終わり印）と巻見出しを区別する:
    # 現在の見出しと同じ行は終わり印（本文段落）として扱う。
    heading_lines = []
    para_lines = []
    cur_heading = None
    for l in lines:
        if l in TITLES and l != cur_heading:
            heading_lines.append(l)
            cur_heading = l
        else:
            para_lines.append(l)
    check(len(heading_lines) == 11, f"見出し行数が11ではない: {len(heading_lines)}")
    check(len(heading_lines) == stats["heading_count"], "見出し数がメタと不一致")
    check(len(para_lines) == stats["paragraph_count"], f"段落数不一致: {len(para_lines)} vs {stats['paragraph_count']}")
    check(sum(len(l) for l in para_lines) == stats["body_chars"], "本文文字数がメタと不一致")
    han_total = sum(len(HAN_RE.findall(l)) for l in para_lines)
    check(han_total == stats["body_han_chars"], f"漢字数不一致: {han_total} vs {stats['body_han_chars']}")
    check(sum(len(l) for l in lines) == stats["file_chars_without_newlines"], "ファイル全体字数がメタと不一致")
    sec = stats["sections"]
    check(len(sec) == 11, "sections が11ではない")
    check(sum(s["paragraphs"] for s in sec) == stats["paragraph_count"], "sections 段落合計が不一致")
    check(sum(s["chars"] for s in sec) == stats["body_chars"], "sections 字数合計が不一致")
    check(sum(s["han_chars"] for s in sec) == stats["body_han_chars"], "sections 漢字合計が不一致")
    # 巻見出しとセクションの対応: テキスト上、見出し行は順番に1回ずつ（巻末重複行に注意）
    pos = 0
    found_all = True
    for title in TITLES:
        try:
            idx = lines.index(title, pos)
        except ValueError:
            found_all = False
            errors.append(f"見出し行が見つからない: {title}")
            continue
        pos = idx + 1
    check(found_all, "巻見出しの並びが不完全")

    # 3. 文字照合（生データ → 整形原文）
    raw_all = ""
    for sec_row in sec:
        pid = sec_row["chapter_id"]
        title = sec_row["title"]
        nodes = [n["text"].strip() for n in raw[pid]["nodes"] if n["text"].strip()]
        if nodes[0].startswith(title + "，"):
            raw_all += title + nodes[0][len(title) + 1:] + "".join(nodes[1:])
        else:
            raw_all += "".join(nodes)
    rebuilt = "".join(lines)
    check(raw_all == rebuilt, "生データと整形原文の文字照合に失敗")
    check(stats["reconstruction_equal"] is True, "reconstruction_equal が True でない")
    check(stats["dropped_heading_commas"] == 4, "見出し直後の読点除去数が4でない")

    # 4. 底本
    base = meta.get("base_text", {})
    check(base.get("status") == "底本未確定", "base_text.status が『底本未確定』でない")
    check(len(meta.get("candidates", [])) >= 4, "底本候補が4件未満")
    check("黄永年" in json.dumps(meta.get("candidates", []), ensure_ascii=False), "黄永年点校本が候補にない")
    check("Wikisource" in json.dumps(meta.get("candidates", []), ensure_ascii=False), "Wikisourceの確認結果がない")

    # 5. 比較データ
    t = cmp_data["totals"]
    rates = []
    for n in ("6", "8", "10"):
        a = t["exact_ngram_both_directions"][n]["leibian_in_changanzhi"]["rate_percent"]
        b = t["exact_ngram_both_directions"][n]["changanzhi_in_leibian"]["rate_percent"]
        rates += [a, b]
        check(0 <= a <= 100 and 0 <= b <= 100, f"ngram rate 範囲外: {n}")
    fz = t["fuzzy_4gram_clause_leibian_vs_changanzhi"]["rate_percent"]
    check(0 <= fz <= 100, "fuzzy rate 範囲外")
    check(len(cmp_data["per_volume"]) == 11, "per_volume が11件でない")
    check(all(r["han_chars"] > 0 for r in cmp_data["per_volume"]), "per_volume に漢字0の巻がある")
    check(cmp_data["markers_in_leibian_text"]["新説曰"] > 0, "新説曰 のカウントが0")

    # 6. README に主要確定値
    for key in [
        f"{stats['paragraph_count']:,}",
        f"{stats['body_chars']:,}",
        f"{stats['body_han_chars']:,}",
        "底本未確定",
        "識典古籍",
        "黄永年",
    ]:
        check(key in readme, f"README に {key!r} の記載がない")

    print(f"チェック項目: {checks}")
    if errors:
        print(f"エラー: {len(errors)}")
        for e in errors:
            print(" -", e)
        return 1
    print("エラー: 0（Phase 0 検証 OK）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
