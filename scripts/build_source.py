# -*- coding: utf-8 -*-
"""
識典古籍「類編長安志」CADAL02086789 の取得済み生データ（原文/raw/shidianguji_CADAL02086789.json）
から、整形原文（原文/類編長安志.txt）と source_meta.json を再生成する。

- 文字は変更しない（句読点・異体字・OCR 誤字もそのまま残す）。
- 1 行＝1 見出し（巻見出しのみ）または 1 段落。
- 巻見出しと本文が同じ段落に結合されている箇所は、見出し部分だけを切り出して見出し行にする。
- 見出し直後に付いている読点（，）だけは整形上取り除く（4 箇所、元データとの差分として検証可能）。
- 巻之一の冒頭に混在している「目録」「證題」は、明白な区切り（「卷之二京城」「類編長安志證題」「類編長安志卷之一，」）で改行を入れて段落を分けるだけにとどめる（文字は増減しない）。

使い方:
  python scripts/build_source.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_PATH = BASE_DIR / "原文" / "raw" / "shidianguji_CADAL02086789.json"
OUT_TXT = BASE_DIR / "原文" / "類編長安志.txt"
META_PATH = BASE_DIR / "原文" / "source_meta.json"

ORDER = [
    "1l5ghprn4g8qc",
    "1l5ghpxa072g2",
    "1l5ghq3ztaed0",
    "1l5ghq88uoy0k",
    "1l5ghqc297t3j",
    "1l5ghqfzopp8g",
    "1l5ghqkf62z28",
    "1l5ghqposyp73",
    "1l5ghqtw41nab",
    "1l5ghr0yltijn",
    "1l5ghr636lo9u",
]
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
CHAPTER_URLS = {
    pid: f"https://www.shidianguji.com/zh/book/CADAL02086789/chapter/{pid}"
    for pid in ORDER
}

HAN_RE = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003134f]"
)


def clean_nodes(raw_nodes: list[dict]) -> list[str]:
    return [n["text"].strip() for n in raw_nodes if n.get("text", "").strip()]


def build_chapter(title: str, nodes: list[str]) -> list[str]:
    """巻見出しを分離し、本文段落のリストを返す。"""
    paras: list[str] = []
    first = nodes[0]
    if first.startswith(title):
        rest = first[len(title):]
        if rest.startswith("，"):
            rest = rest[1:]  # 見出し直後の読点のみ除去（検証で差分として扱う）
        if rest.strip():
            paras.append(rest.strip())
        paras.extend(nodes[1:])
    else:
        raise ValueError(f"巻見出しが見つかりません: {title} / {first[:40]}")

    if title == "類編長安志卷之一":
        # 目録・證題・巻一本文の区切りで改行を入れる（文字は増減しない）
        paras = _split_before(paras, "卷之二京城", keep_left=True)
        paras = _split_at(paras, "類編長安志證題")
        paras = _split_at(paras, "類編長安志卷之一，")
    return paras


def _split_before(paras: list[str], marker: str, keep_left: bool = True) -> list[str]:
    out: list[str] = []
    for t in paras:
        i = t.find(marker)
        if i > 0:
            out.append(t[:i])
            out.append(t[i:])
        else:
            out.append(t)
    return out


def _split_at(paras: list[str], marker: str) -> list[str]:
    out: list[str] = []
    for t in paras:
        i = t.find(marker)
        if i > 0:
            out.append(t[:i])
            out.append(t[i:])
        else:
            out.append(t)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.loads(RAW_PATH.read_text(encoding="utf-8"))

    raw_all = ""
    lines: list[str] = []
    sections: list[dict] = []
    dropped_commas = 0

    for pid, title in zip(ORDER, TITLES):
        rec = data[pid]
        nodes = clean_nodes(rec["nodes"])
        if nodes[0].startswith(title + "，"):
            dropped_commas += 1
            raw_all += title + nodes[0][len(title) + 1:] + "".join(nodes[1:])
        else:
            raw_all += "".join(nodes)
        paras = build_chapter(title, nodes)
        lines.append(title)
        lines.extend(paras)

        chars = sum(len(t) for t in paras)
        han_chars = sum(len(HAN_RE.findall(t)) for t in paras)
        sections.append(
            {
                "title": title,
                "chapter_id": pid,
                "url": CHAPTER_URLS[pid],
                "paragraphs": len(paras),
                "chars": chars,
                "han_chars": han_chars,
                "other_chars": chars - han_chars,
            }
        )
        print(f"{title}: {len(paras)} 段落 / {chars} 字（漢字 {han_chars}）")

    # 検証: 生データの全文字（見出し直後の読点を除く）が整形原文に過不足なく残っていること
    normalized_raw = raw_all
    rebuilt = "".join(lines)
    if normalized_raw != rebuilt:
        # 最初の差分を表示
        for i, (a, b) in enumerate(zip(normalized_raw, rebuilt)):
            if a != b:
                raise SystemExit(
                    f"文字照合エラー: 位置 {i} で不一致\n raw: {normalized_raw[i-30:i+30]!r}\n out: {rebuilt[i-30:i+30]!r}"
                )
        raise SystemExit(
            f"文字照合エラー: 長さ不一致 raw={len(normalized_raw)} out={len(rebuilt)}"
        )

    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    total_paras = sum(s["paragraphs"] for s in sections)
    total_chars = sum(s["chars"] for s in sections)
    total_han = sum(s["han_chars"] for s in sections)
    meta = {
        "book": "類編長安志",
        "title": "類編長安志",
        "author": {
            "compiler": "元・駱天驤（飛卿、藏齋遺老）",
            "collator": "元・薛延年（開成路儒學教授）",
            "note": "巻頭題記に『京兆路儒學教授駱天驤纂編／開成路儒學教授薛延年校正』とある。",
        },
        "source_platform": "識典古籍（www.shidianguji.com）",
        "source_book_id": "CADAL02086789",
        "source_url": "https://www.shidianguji.com/zh/book/CADAL02086789",
        "chapter_urls": CHAPTER_URLS,
        "raw_file": "原文/raw/shidianguji_CADAL02086789.json",
        "raw_fetched_at_utc": "2026-12-29T12:25:18Z",
        "raw_fetch_note": "ブラウザ（OpenCode 内蔵 Chromium）で識典古籍の各章ページを表示し、描画後の本文（article.chapter-reader の H2/P）を取得。API 応答ヘッダの Date が 2026-12-29 12:25:18 GMT。",
        "text_quality_notice": "識典古籍の画面に『文字爲機器OCR結果，使用前注意核對原圖』『AI整理』と表示。文字は機械OCRに由来し、誤字・脱字・段落の乱れを含む（例: 卷首「足復」「衮爲」「登沙」、卷二「元礼三年」など）。校勘は未実施。",
        "license": {
            "original_work": "パブリックドメイン（元・駱天驤、1296年成書。著作権保護期間満了）",
            "ocr_text": "識典古籍のOCRテキスト。プラットフォームの利用規約は未確認。出典（識典古籍・書名・URL・取得日）を明記して使用する。",
        },
        "base_text": {
            "status": "底本未確定",
            "provisional": "識典古籍 OCRテキスト（CADAL02086789）を暫定的な底本（整形原文の原材料）とした。",
            "witness_information": "識典古籍の書誌画面には版本・所蔵館の明示なし（書誌ID CADAL02086789 のみ）。元刻本は失伝し、伝世するのは明・清の抄本類（黄永年点校本の説明では南京図書館・北京図書館（現国家図書館）蔵明抄本を参合）。",
            "decision_required": "学術的底本は黄永年点校本（中華書局1990／三秦出版社2006／中華書局2025）とするのが望ましい。ただし当方で点校本の本文データは入手していない。点校本を底本とするか、識典古籍OCRを暫定底本のまま進めるか、所有者の判断を仰ぐ。",
        },
        "candidates": [
            {
                "id": "huang_1990_2006_2025",
                "name": "黄永年点校本『類編長安志』（中華書局1990／三秦出版社2006／中華書局2025）",
                "type": "活字点校本（紙媒体）",
                "coverage": "全10巻・卷首（引・序・考証・目録・図）",
                "pros": "南京図書館・北京図書館蔵明抄本を参合し、他校・校勘を施した標準的な学術底本。脱誤が最も少ない。",
                "cons": "オンラインで自由に使える全文データは今回確認できず、点校本の入手・入力許諾・底本購入が必要。",
                "recommendation": "底本として第一候補（要所有者判断）。",
            },
            {
                "id": "shidianguji_CADAL02086789",
                "name": "識典古籍『類編長安志』CADAL02086789（機械OCR・AI整理）",
                "type": "電子テキスト（OCR）",
                "coverage": "卷首＋卷之一〜卷之十（全10巻そろう。卷首に引・序2篇・安西路州県図/青門州県図の崩れ文字を含む。目録・證題は卷之一の冒頭に混在）",
                "pros": "繁体字を保ち、句読点・段落分けがあり、無料で全文参照でき、巻ごとのURLで出典を示せる。",
                "cons": "OCR誤字・脱字が多い（卷四・卷六〜九は断片化した短段落も多い）。見出し・目録の構造は原書と不一致（卷之一冒頭に目録が混入）。版本・所蔵館の表示なし。",
                "recommendation": "今回は暫定底本として採用し、整形原文を作成。底本として確定するには原図（スキャン画像）との照合が必要。",
            },
            {
                "id": "diancang",
                "name": "中華典藏『類編長安志』（diancang.xyz）",
                "type": "電子テキスト（簡体字・無句読点、点校本系の本文と推定）",
                "coverage": "目録・引・序・證題・卷之一〜卷之十",
                "pros": "文字は識典本より正確な箇所が多く（例: 卷首「足履」「裒為一集」「登涉」）、原注を【】で区別。巻十は碑刻ごとに見出しが立つ。",
                "cons": "簡体字への変換があり（乾→干、餘→余 など固有名詞の字形が変わる）、句読点がなく、出典・底本・利用条件の明示がない。『左牙右厂来』のような字形注記もあり、単純に原文として使えない。",
                "recommendation": "識典本の誤字判定・対校の参考資料に使う（底本には不適）。",
            },
            {
                "id": "ctext",
                "name": "中國哲學書電子化計劃『類編長安志』（res=612273 / res=3459846）",
                "type": "電子テキスト（機械OCR）",
                "coverage": "全6チャンク（卷之一〜卷之十相当）",
                "pros": "北京大学図書館蔵スキャン（CADAL）ベースとされる。",
                "cons": "OCRの誤認識が激しく、本文として判読できない箇所が多い（res=612273 はやや良好とされるが確認した範囲では本案の代替にはならず）。",
                "recommendation": "対校参考程度。底本には不適。",
            },
            {
                "id": "wikisource",
                "name": "Wikisource（zh.wikisource.org）",
                "type": "—",
                "coverage": "なし",
                "pros": "—",
                "cons": "2026-12-29 時点で「類編長安志」「类编长安志」のページは存在しない（API検索・intitle検索で0件）。",
                "recommendation": "底本にできない。",
            },
        ],
        "format_note": "原文/類編長安志.txt は 1行＝1見出し（巻見出し11行のみ。小見出しは本文中に埋め込まれたまま）または1段落。巻頭題記と本文が同一ノードの場合は巻見出しだけを切り出す。見出し直後の読点4箇所（卷二・四・七・十）は整形のため除去。卷之一冒頭の目録・證題は、元データの文字を変えずに区切り位置で改行のみ入れた（卷之一は「目録・證題」と「卷之一本文」が混在）。空白段落は除去。原文の文字・異体字・OCR誤字は一切書き換えていない。割り注（双行注）は識典本では本文と区別されないため、括弧化も未実施。",
        "stats": {
            "line_count_total": len(lines),
            "heading_count": len(TITLES),
            "paragraph_count": total_paras,
            "body_chars": total_chars,
            "body_han_chars": total_han,
            "body_other_chars": total_chars - total_han,
            "file_chars_without_newlines": sum(len(x) for x in lines),
            "raw_chars_without_headings_commas": len(normalized_raw),
            "dropped_heading_commas": dropped_commas,
            "reconstruction_equal": normalized_raw == rebuilt,
            "sections": sections,
        },
    }
    META_PATH.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"出力: {OUT_TXT} ({len(lines)} 行)")
    print(f"出力: {META_PATH}")
    print(
        f"合計: 見出し {len(TITLES)} / 段落 {total_paras} / 本文 {total_chars} 字（漢字 {total_han}・その他 {total_chars-total_han}）"
    )
    print("文字照合: OK（見出し直後の読点4箇所を除き過不足なし）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
