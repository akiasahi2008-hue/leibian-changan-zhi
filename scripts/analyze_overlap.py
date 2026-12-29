# -*- coding: utf-8 -*-
"""
『類編長安志』（識典古籍OCR・暫定底本）と宋敏求『長安志』（親フォルダ ../長安志 の巻1〜20）の
重複度を機械的に測定し、原文/comparison_changanzhi.json に保存する。

指標:
  1. 漢字のみに正規化した全文の n-gram（6/8/10）重複率（両方向）
  2. 節（。；！？改行で分割）単位の曖昧一致: 節の漢字4-gramの50%以上が長安志に存在する節を
     「長安志と重なる節」とみなし、文字数で重み付けした割合（巻別・全体）
  3. 増補・独自部分の手がかり語の出現回数（新説曰・長安志への言及・元号など）

注意: 類編長安志のOCR誤字・脱文、長安志側の表記ゆれにより、重複率は過小評価になりうる。
数値は「全訳範囲の判断材料」であり、厳密な校勘ではない。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LB_TXT = BASE_DIR / "原文" / "類編長安志.txt"
CZ_DIR = BASE_DIR.parent / "長安志" / "原文"
OUT_PATH = BASE_DIR / "原文" / "comparison_changanzhi.json"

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
CLAUSE_SPLIT = re.compile(r"[。；！？\n]")


def han_only(s: str) -> str:
    return "".join(HAN_RE.findall(s))


def load_lb() -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = None
    for line in LB_TXT.read_text(encoding="utf-8").splitlines():
        # 巻末に置かれた「類編長安志卷之X」の単独行（終わり印）と巻見出しを区別する:
        # 現在の巻名と同じ行は終わり印とみなし、本文側に残す。
        if line in TITLES and line != current:
            current = line
            sections[current] = []
        elif line.strip() and current:
            sections[current].append(line)
    return sections


def load_cz() -> str:
    parts = []
    for i in range(1, 21):
        p = CZ_DIR / f"巻{i}.txt"
        if not p.exists():
            raise FileNotFoundError(p)
        parts.append(p.read_text(encoding="utf-8"))
    return "\n".join(parts)


def ngram_stats(a: str, b: str, n: int) -> dict:
    bg = set(b[i : i + n] for i in range(len(b) - n + 1))
    grams = [a[i : i + n] for i in range(len(a) - n + 1)]
    hit = sum(1 for g in grams if g in bg)
    return {
        "hits": hit,
        "total": len(grams),
        "rate_percent": round(hit / len(grams) * 100, 2) if grams else None,
    }


def fuzzy_clause_match(text: str, target_grams: set[str], n: int = 4, threshold: float = 0.5) -> dict:
    total = 0
    matched = 0
    for clause in CLAUSE_SPLIT.split(text):
        ch = han_only(clause)
        if len(ch) < 8:
            continue
        total += len(ch)
        grams = [ch[i : i + n] for i in range(len(ch) - n + 1)]
        rate = sum(1 for g in grams if g in target_grams) / len(grams)
        if rate >= threshold:
            matched += len(ch)
    return {
        "matched_chars": matched,
        "total_chars": total,
        "rate_percent": round(matched / total * 100, 2) if total else None,
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    lb_sections = load_lb()
    cz_text = load_cz()
    cz_han = han_only(cz_text)
    lb_all_text = "\n".join("\n".join(v) for v in lb_sections.values())
    lb_han = han_only(lb_all_text)

    cz_ngrams = {
        n: set(cz_han[i : i + n] for i in range(len(cz_han) - n + 1))
        for n in (4, 6, 8, 10)
    }

    per_volume = []
    tot_fuzzy = [0, 0]
    tot_8 = [0, 0]
    for title in TITLES:
        text = "\n".join(lb_sections[title])
        h = han_only(text)
        fz = fuzzy_clause_match(text, cz_ngrams[4], n=4, threshold=0.5)
        n8 = ngram_stats(h, cz_han, 8)
        tot_fuzzy[0] += fz["matched_chars"]
        tot_fuzzy[1] += fz["total_chars"]
        tot_8[0] += n8["hits"]
        tot_8[1] += n8["total"]
        per_volume.append(
            {
                "title": title,
                "han_chars": len(h),
                "exact_8gram": n8,
                "fuzzy_4gram_clause": fz,
            }
        )

    marker_terms = [
        "新説曰",
        "駱氏新説",
        "長安志",
        "至元",
        "元貞",
        "大德",
        "中統",
        "大元",
        "皇元",
    ]
    markers = {k: lb_all_text.count(k) for k in marker_terms}

    result = {
        "description": "『類編長安志』（識典古籍OCR暫定テキスト）と宋敏求『長安志』（../長安志/原文/巻1〜20.txt）の機械的比較",
        "sources": {
            "leibian": "原文/類編長安志.txt（見出し行を除く本文）",
            "changanzhi": "../長安志/原文/巻1.txt〜巻20.txt（親フォルダ・読み取りのみ）",
        },
        "normalization": "漢字（CJK統合漢字・拡張A/B〜）のみを抽出。句読点・空白・括弧・ラテン文字等は除去。",
        "totals": {
            "changanzhi_han_chars": len(cz_han),
            "leibian_han_chars": len(lb_han),
            "exact_ngram_both_directions": {
                str(n): {
                    "leibian_in_changanzhi": ngram_stats(lb_han, cz_han, n),
                    "changanzhi_in_leibian": ngram_stats(cz_han, lb_han, n),
                }
                for n in (6, 8, 10)
            },
            "fuzzy_4gram_clause_leibian_vs_changanzhi": {
                "matched_chars": tot_fuzzy[0],
                "total_chars": tot_fuzzy[1],
                "rate_percent": round(tot_fuzzy[0] / tot_fuzzy[1] * 100, 2),
            },
            "exact_8gram_leibian_vs_changanzhi": {
                "hits": tot_8[0],
                "total": tot_8[1],
                "rate_percent": round(tot_8[0] / tot_8[1] * 100, 2),
            },
        },
        "per_volume": per_volume,
        "markers_in_leibian_text": markers,
        "caveats": [
            "OCR誤字・脱文、長安志側の表記ゆれにより重複率は過小評価になりうる。",
            "『長安志』には類編が引く他書（三輔黄図・両京新記など）と共通する記事もあり、一致＝長安志由来と即断できない。",
            "節の分割は句読点依存のため、OCRで句読点が乱れた箇所は過小評価になる。",
            "増補の識別は『新説曰』など明示マーカー以外は機械的に不可能。全訳範囲の判断材料として使う。",
        ],
    }
    OUT_PATH.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(f"長安志 漢字: {len(cz_han)} / 類編長安志 漢字: {len(lb_han)}")
    for n in (6, 8, 10):
        a = result["totals"]["exact_ngram_both_directions"][str(n)]["leibian_in_changanzhi"]
        b = result["totals"]["exact_ngram_both_directions"][str(n)]["changanzhi_in_leibian"]
        print(
            f"exact {n}-gram: 類編→長安志 {a['rate_percent']}% ({a['hits']}/{a['total']}) / 長安志→類編 {b['rate_percent']}%"
        )
    print(
        f"fuzzy 4-gram 節一致: {result['totals']['fuzzy_4gram_clause_leibian_vs_changanzhi']['rate_percent']}% ({tot_fuzzy[0]}/{tot_fuzzy[1]})"
    )
    for row in per_volume:
        print(
            f"  {row['title']}: exact8 {row['exact_8gram']['rate_percent']}% / fuzzy4節 {row['fuzzy_4gram_clause']['rate_percent']}% (漢字 {row['han_chars']})"
        )
    print("markers:", markers)
    print(f"保存: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
