# -*- coding: utf-8 -*-
"""
和訳/訳文/*.json（line_id → 訳文）を 原文/行対応表.json と突き合わせて統合し、
和訳/類編長安志_和訳.json・.txt・.md と 和訳/訳文統計.json を生成する。

- 訳文は 1 行 = 1 行（改行なし）。空訳・未知の line_id・重複をエラーにする。
- scope=="exclude"（toc/map/end）の行は翻訳対象外。それ以外の未訳行は「未訳」として許容し、
  統計に巻別の進捗（訳了行/対象行）を出す（巻単位の中間報告用）。
"""
from __future__ import annotations

import json
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS_PATH = ROOT / "原文" / "行対応表.json"
NOTES_PATH = ROOT / "原文" / "校注.json"
TRANS_DIR = ROOT / "和訳" / "訳文"
OUT_JSON = ROOT / "和訳" / "類編長安志_和訳.json"
OUT_TXT = ROOT / "和訳" / "類編長安志_和訳.txt"
OUT_MD = ROOT / "和訳" / "類編長安志_和訳.md"
OUT_STATS = ROOT / "和訳" / "訳文統計.json"

VOLUME_ORDER = [
    "類編長安志卷首", "類編長安志卷之一", "類編長安志卷之二", "類編長安志卷之三",
    "類編長安志卷之四", "類編長安志卷之五", "類編長安志卷之六", "類編長安志卷之七",
    "類編長安志卷之八", "類編長安志卷之九", "類編長安志卷之十",
]
VOLUME_LABEL = {v: v.replace("類編長安志", "") for v in VOLUME_ORDER}


def load_translations() -> dict[str, str]:
    out: dict[str, str] = {}
    for f in sorted(TRANS_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8-sig"))
        for k, v in data.items():
            if k in out:
                raise RuntimeError(f"重複した line_id: {k} ({f.name})")
            if not isinstance(v, str) or not v.strip():
                raise RuntimeError(f"空の訳文: {k} ({f.name})")
            if "\n" in v or "\r" in v:
                raise RuntimeError(f"改行を含む訳文: {k} ({f.name})")
            out[k] = v
    return out


def source_hint(original: str) -> str:
    if "新説曰" in original or "新説" in original:
        return "駱氏増補（新説）"
    if "長安志" in original:
        return "長安志への言及あり"
    return ""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    split = json.loads(ROWS_PATH.read_text(encoding="utf-8"))
    rows = split["rows"]
    notes = json.loads(NOTES_PATH.read_text(encoding="utf-8"))["notes"]
    trans = load_translations()

    by_id = {r["line_id"]: r for r in rows}
    unknown = [k for k in trans if k not in by_id]
    if unknown:
        raise RuntimeError(f"行対応表にない line_id: {unknown[:5]}")
    bad_scope = [k for k in trans if by_id[k]["scope"] != "translate"]
    if bad_scope:
        raise RuntimeError(f"翻訳対象外の行に訳文がある: {bad_scope[:5]}")

    notes_by_line: dict[str, list[dict]] = {}
    for n in notes:
        notes_by_line.setdefault(n["line_id"], []).append(n)

    out_rows = []
    for r in rows:
        tr = trans.get(r["line_id"])
        if tr is None:
            continue
        out_rows.append({
            "line_id": r["line_id"],
            "volume": r["volume"],
            "para_no": r["para_no"],
            "kind": r["kind"],
            "original": r["text"],
            "translation": tr,
            "notes": [n["id"] for n in notes_by_line.get(r["line_id"], [])],
            "source_hint": source_hint(r["text"]),
        })

    # 巻別進捗
    per_volume = []
    for v in VOLUME_ORDER:
        vr = [r for r in rows if r["volume"] == v]
        target = [r for r in vr if r["scope"] == "translate"]
        done = [r for r in out_rows if r["volume"] == v]
        vnotes = [n for n in notes if n["volume"] == v]
        per_volume.append({
            "volume": v,
            "label": VOLUME_LABEL[v],
            "first_line_id": vr[0]["line_id"],
            "last_line_id": vr[-1]["line_id"],
            "lines_total": len(vr),
            "translate_target_lines": len(target),
            "excluded_lines": sum(1 for r in vr if r["scope"] == "exclude"),
            "translated_lines": len(done),
            "remaining_lines": len(target) - len(done),
            "complete": len(done) == len(target),
            "translation_chars": sum(len(x["translation"]) for x in done),
            "original_chars_translated": sum(len(x["original"]) for x in done),
            "notes": len(vnotes),
            "poems": 0,
        })

    translated_count = len(out_rows)
    stats = {
        "total_translated_lines": translated_count,
        "complete_volumes": [p["label"] for p in per_volume if p["complete"]],
        "original_chars": sum(len(x["original"]) for x in out_rows),
        "translation_chars": sum(len(x["translation"]) for x in out_rows),
        "notes_total": len(notes),
        "lines_by_kind": {
            k: sum(1 for x in out_rows if x["kind"] == k)
            for k in sorted({x["kind"] for x in out_rows})
        },
        "per_volume": per_volume,
    }
    json_out = {
        "title": "類編長安志 現代日本語訳（原文1行＝和訳1行・巻単位で進行中）",
        "source": "識典古籍『類編長安志』CADAL02086789（機械OCR・暫定底本）→ 原文/類編長安志.txt → 原文/行対応表.json",
        "note": "scope=exclude の行（目録・證題・州県図ラベル・巻末題記行）は翻訳対象外。未訳の巻は順次追加する。",
        "stats": stats,
        "rows": out_rows,
    }
    OUT_JSON.write_text(json.dumps(json_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # テキスト（行ID＋訳文）
    txt: list[str] = []
    cur_v = None
    for x in out_rows:
        if x["volume"] != cur_v:
            cur_v = x["volume"]
            txt.append(f"\n## {VOLUME_LABEL[cur_v]}")
        prefix = f"### [{x['line_id']}] " if x["kind"] in ("h2", "meta") else f"[{x['line_id']}] "
        txt.append(prefix + x["translation"])
    OUT_TXT.write_text("\n".join(txt).lstrip("\n") + "\n", encoding="utf-8", newline="\n")

    # Markdown（巻・行ID・校注参照付き）
    md = ["# 『類編長安志』現代日本語訳（巻単位で進行中）", "",
          "原文1行＝和訳1行の鏡写し。行IDは `原文/行対応表.json` に対応する。目録・州県図ラベル・巻末題記行は翻訳対象外。", ""]
    cur_v = None
    for x in out_rows:
        if x["volume"] != cur_v:
            cur_v = x["volume"]
            md.append(f"## {VOLUME_LABEL[cur_v]}")
            md.append("")
        ref = f"〔校注: {', '.join(x['notes'])}〕" if x["notes"] else ""
        if x["kind"] == "h2":
            md.append(f"### {x['translation']}  〔{x['line_id']}〕")
        elif x["kind"] == "meta":
            md.append(f"**{x['translation']}**  〔{x['line_id']}〕")
        else:
            md.append(f"- **{x['line_id']}** {x['translation']}{ref}")
        md.append("")
    OUT_MD.write_text("\n".join(md), encoding="utf-8", newline="\n")

    OUT_STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: stats[k] for k in ("total_translated_lines", "complete_volumes", "translation_chars", "notes_total")}, ensure_ascii=False))
    for p in per_volume:
        print(f"  {p['label']}: 訳了 {p['translated_lines']}/{p['translate_target_lines']} 行（訳文 {p['translation_chars']} 字・校注 {p['notes']} 件）{' 完了' if p['complete'] else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
