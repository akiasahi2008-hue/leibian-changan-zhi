# -*- coding: utf-8 -*-
"""
Phase 1 T1-1: 原文/類編長安志.txt（整形原文 2,131 行）を行対応表に変換する。

方針（巻単位で翻訳する前提の基本設計。詩行の句分割は詩を含む巻の翻訳時に追加する）:
- 行の基本単位は Phase 0 の整形原文 1 行（見出しまたは段落）。『長安志』既存ページと同じ段落単位のミラー。
- kind:
  h2   … 巻見出し（11 行）
  meta … 巻頭題記・纂編者/校正者行・巻末題記行（9 行）
  toc  … 卷之一冒頭に混入した目録・證題（41 行、翻訳対象外）
  map  … 卷首の安西路州県図・青門州県図のラベル列（2 行、OCR 崩壊のため翻訳対象外）
  end  … 巻末に単独行で置かれた「類編長安志卷之X」（5 行、翻訳対象外）
  prose… 上記以外の散文段落（残り。詩・韻文の引用は段落内にある限り prose として扱い、訳注で韻文の旨を示す）
- scope: translate / exclude（toc・map・end は原文保持のみ）
- 行IDは全体通し番号 L001..（表記は行数に応じて 4 桁: L0001 形式）。
- 行を原文順に連結すると 原文/類編長安志.txt（改行を除く）と一致することを検証する。

出力: 原文/行対応表.json, 原文/行対応表.csv, 原文/類編長安志_行分割.txt
使い方: python scripts/split_lines.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "原文" / "類編長安志.txt"
OUT_JSON = ROOT / "原文" / "行対応表.json"
OUT_CSV = ROOT / "原文" / "行対応表.csv"
OUT_TXT = ROOT / "原文" / "類編長安志_行分割.txt"
OUT_STATS = ROOT / "原文" / "行分割統計.json"


def classify(volume: str, text: str, is_heading: bool, allow_toc: bool) -> tuple[str, str, str]:
    """(kind, scope, split_basis) を返す。"""
    if is_heading:
        return "h2", "translate", "巻見出し（Phase 0 整形原文の見出し行）"
    if text == volume:
        return "end", "exclude", "巻末の単独題記行（原文保持のみ・翻訳対象外）"
    if volume == "類編長安志卷首" and (text.startswith("潼關黄河") or text.startswith("青門州縣圖")):
        return "map", "exclude", "州県図の地名ラベル列（OCR崩壊・翻訳対象外）"
    if volume == "類編長安志卷之一" and allow_toc and not text.startswith("類編長安志卷之一，"):
        # 巻一見出し直後〜巻頭題記行の直前までが目録・證題
        return "toc", "exclude", "目録・證題（卷之一冒頭に混入。原文保持のみ・翻訳対象外）"
    if (
        text.startswith("類編長安志卷之一，")
        or text.startswith("京兆路儒學教授")
        or text == "路儒學教授薛延年校正。"
        or text in ("校正", "校正山水")
    ):
        return "meta", "translate", "巻頭題記・纂編者/校正者行"
    return "prose", "translate", "段落（Phase 0 整形原文の1段落＝1行）"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    meta = json.loads((ROOT / "原文" / "source_meta.json").read_text(encoding="utf-8"))
    titles = [s["title"] for s in meta["stats"]["sections"]]
    lines = SRC.read_text(encoding="utf-8").splitlines()

    rows: list[dict] = []
    volume = None
    toc_open = False
    para_no = 0
    n = 0
    for line in lines:
        n += 1
        is_heading = line in titles and line != volume
        if is_heading:
            volume = line
            toc_open = volume == "類編長安志卷之一"
            para_no = 0
            kind, scope, basis = "h2", "translate", "巻見出し（Phase 0 整形原文の見出し行）"
            rows.append({
                "line_id": f"L{n:04d}", "volume": volume, "para_no": 0, "kind": kind,
                "scope": scope, "text": line, "split_basis": basis,
            })
            continue
        if volume == "類編長安志卷之一" and line.startswith("類編長安志卷之一，"):
            toc_open = False
        kind, scope, basis = classify(volume, line, False, toc_open)
        if kind not in ("end",):
            para_no += 1
        else:
            basis = "巻末の単独題記行（原文保持のみ・翻訳対象外）"
        rows.append({
            "line_id": f"L{n:04d}", "volume": volume, "para_no": para_no if kind != "end" else 0,
            "kind": kind, "scope": scope, "text": line, "split_basis": basis,
        })

    # 検証: 連結すると整形原文と完全一致（改行を除く）
    if "".join(r["text"] for r in rows) != "".join(lines):
        raise SystemExit("復元照合エラー: 行対応表を連結しても整形原文と一致しません")

    OUT_TXT.write_text("\n".join(r["text"] for r in rows) + "\n", encoding="utf-8", newline="\n")
    fields = ["line_id", "volume", "para_no", "kind", "scope", "text", "split_basis"]
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    kinds = Counter(r["kind"] for r in rows)
    scopes = Counter(r["scope"] for r in rows)
    per_volume = []
    for t in titles:
        vr = [r for r in rows if r["volume"] == t]
        per_volume.append({
            "volume": t,
            "first_line_id": vr[0]["line_id"],
            "last_line_id": vr[-1]["line_id"],
            "lines": len(vr),
            "h2": sum(1 for r in vr if r["kind"] == "h2"),
            "meta": sum(1 for r in vr if r["kind"] == "meta"),
            "prose": sum(1 for r in vr if r["kind"] == "prose"),
            "toc": sum(1 for r in vr if r["kind"] == "toc"),
            "map": sum(1 for r in vr if r["kind"] == "map"),
            "end": sum(1 for r in vr if r["kind"] == "end"),
            "translate_lines": sum(1 for r in vr if r["scope"] == "translate"),
            "exclude_lines": sum(1 for r in vr if r["scope"] == "exclude"),
            "translate_original_chars": sum(len(r["text"]) for r in vr if r["scope"] == "translate"),
        })
    stats = {
        "total_lines": len(rows),
        "kinds": dict(kinds),
        "scopes": dict(scopes),
        "translate_lines": scopes.get("translate", 0),
        "exclude_lines": scopes.get("exclude", 0),
        "per_volume": per_volume,
        "policy": "行＝Phase 0 整形原文の1行（見出しまたは段落）。目録・州県図ラベル・巻末題記行は原文保持のみ（翻訳対象外）。詩行の句分割は詩を含む巻の翻訳時に poem 種別として追加する。",
    }
    OUT_STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    OUT_JSON.write_text(
        json.dumps({"stats": stats, "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    print(json.dumps({k: stats[k] for k in ("total_lines", "kinds", "scopes")}, ensure_ascii=False))
    for pv in per_volume:
        print(pv["volume"], pv["first_line_id"], "-", pv["last_line_id"], "lines", pv["lines"], "translate", pv["translate_lines"], "exclude", pv["exclude_lines"])
    print("保存:", OUT_JSON, OUT_CSV, OUT_TXT, OUT_STATS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
