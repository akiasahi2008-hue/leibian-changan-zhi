# -*- coding: utf-8 -*-
"""
T2-2: 解説カード（解説/解説カード.json）を生成する。

- 各巻カード（11枚）に 概要／『長安志』との関係／地理／変遷／人物・用語／出典 を載せる。
- 抽出968項目（解説/抽出_*.json）と GIS対応表893件（解説/GIS対応表*.json）を集計し、
  GISの「対応」「推定同定（要確認）」を各巻カードから地図（../長安志/map/index.html）へ導線する。
- 巻首・卷一の人物・地名・用語・書名は抽出データから一覧カードを作る。
- 出力は scripts/build_page.py が読む。手作業で編集しない。

使い方: python scripts/build_cards.py
"""
from __future__ import annotations

import html
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "解説" / "解説カード.json"
GIS = "../長安志/map/index.html"

VOLUME_LABELS = ["卷首", "卷之一", "卷之二", "卷之三", "卷之四", "卷之五",
                 "卷之六", "卷之七", "卷之八", "卷之九", "卷之十"]
VOLUME_FULL = {"卷首": "類編長安志卷首", "卷之一": "類編長安志卷之一", "卷之二": "類編長安志卷之二",
               "卷之三": "類編長安志卷之三", "卷之四": "類編長安志卷之四", "卷之五": "類編長安志卷之五",
               "卷之六": "類編長安志卷之六", "卷之七": "類編長安志卷之七", "卷之八": "類編長安志卷之八",
               "卷之九": "類編長安志卷之九", "卷之十": "類編長安志卷之十"}
EXTRACT_FILES = {
    "卷首": "抽出_巻首巻一.json", "卷之一": "抽出_巻首巻一.json",
    "卷之二": "抽出_巻二.json", "卷之三": "抽出_巻三.json", "卷之四": "抽出_巻四.json",
    "卷之五": "抽出_巻五.json", "卷之六": "抽出_巻六.json", "卷之七": "抽出_巻七.json",
    "卷之八": "抽出_巻八.json", "卷之九": "抽出_巻九.json", "卷之十": "抽出_巻十.json",
}
GIS_FILES = {
    "卷首": "GIS対応表.json", "卷之一": "GIS対応表.json",
    "卷之二": "GIS対応表_巻二.json", "卷之三": "GIS対応表_巻三.json", "卷之四": "GIS対応表_巻四.json",
    "卷之五": "GIS対応表_巻五.json", "卷之六": "GIS対応表_巻六.json", "卷之七": "GIS対応表_巻七.json",
    "卷之八": "GIS対応表_巻八.json", "卷之九": "GIS対応表_巻九.json", "卷之十": "GIS対応表_巻十.json",
}
STATUS_MATCH = "対応"
STATUS_INFER = "推定同定（要確認）"
STATUS_NONE = "未収録"

VOLUME_INFO = {
    "卷首": {
        "title": "卷首：引・序・州県図——本書の成立と対象",
        "summary": "駱天驤の引、賈戩の序、王利用の序、および安西路・青門の州県図（OCR崩れ）からなる。長安の沿革と編纂の趣旨、先行書への姿勢を示す。",
        "relation": "宋代の『長安志』を分類改編し、宋金元の沿革を補う立場を序で述べる。序に『長安志』への言及がある。",
        "history": "序文は元貞2年（1296）の成書を伝える。州県図は元代の安西路周辺を示すが、OCRが崩壊している。",
        "people_glossary": "駱天驤・賈戩・王利用ら序者。抽出85項目は卷之一と合同で数える。",
    },
    "卷之一": {
        "title": "卷之一：京兆府と管轄州県",
        "summary": "京兆府の州境・四至・土貢・管轄郡県と、奉天・武功・醴泉・永壽・好畤など各州県の沿革を列挙する。",
        "relation": "『長安志』の州県・沿革記事を類編し、金元の新設州県（恒州・郿州など）を「新説」で補う。",
        "history": "漢の京兆尹・左馮翊・右扶風から唐の京兆府、金の京兆府、元の安西路へ至る沿革を記す。",
        "people_glossary": "抽出85項目（人物28・地名19・施設10・用語13・書名15）を収録。人物・地名・用語・書名の一覧カードを参照。",
    },
    "卷之二": {
        "title": "卷之二：京城・宮殿・坊名",
        "summary": "周の鎬京・秦の咸陽・漢の長安城・隋の大興城・唐の長安城を述べ、漢の未央宮・建章宮、唐の大明宮・興慶宮などの宮殿・殿・門・樓・池、東西105坊の坊名を列挙する。",
        "relation": "『長安志』の京城・宮殿・坊名を類編。漢代宮殿は『三輔黄圖』など、唐の宮殿は『長安志』に依拠する部分が多い。",
        "history": "周・秦・漢・隋・唐の都城変遷を追い、坊名一覧（東50坊・西55坊）を示す。",
        "people_glossary": "抽出192項目（坊105・都城7・宮殿43・殿29・門4ほか）。",
    },
    "卷之三": {
        "title": "卷之三：郊社・學校・苑囿・池沼・臺榭",
        "summary": "圓丘・郊社・明堂・辟雍・太學、上林苑・唐禁苑などの苑囿、昆明池・曲江池・興慶池などの池沼、靈臺・柏梁臺・凌煙閣・勤政務本樓・花萼相輝樓などの臺榭館閣を収録する。",
        "relation": "『長安志』の禮制・苑囿・池沼・臺榭を類編し、唐代の宮殿樓閣を詳述する。",
        "history": "漢代の上林苑・昆明池から唐代の曲江池・興慶池・大明宮諸樓へ至る変遷を記す。",
        "people_glossary": "抽出65項目（郊社6・學校1・苑囿15・池沼21・臺榭11・官署1・樓閣10）。",
    },
    "卷之四": {
        "title": "卷之四：堂宅亭園・街市里第",
        "summary": "堂・宅・亭・園（偃月堂・德星堂・合歡堂・成德堂・李林甫宅・郭子儀宅・沉香亭・芙蓉園・杏園など）と、八街九陌・九市・東市・西市・尚冠里・戚里などの街市里第を収録する。",
        "relation": "『長安志』の宅・亭・園・街市記事を類編。唐の坊内宅園の記述を多く含む。",
        "history": "漢代の街市里第と唐代の宅園を併載する。OCRの断片が多く校注27件で補う。",
        "people_glossary": "抽出62項目（堂12・宅8・亭13・園11・街8・市6・里4）。",
    },
    "卷之五": {
        "title": "卷之五：寺觀・廟祠",
        "summary": "慈恩寺・安國寺・興善寺・大莊嚴寺・崇聖寺・章敬寺・大薦福寺・青龍寺・香積寺などの寺院、太清宮・唐昌觀・玄都觀・興唐觀・乾元觀・太一宮・重陽宮などの道觀、太廟・四皓廟・旌儒廟・三皇廟などの廟祠を収録する。",
        "relation": "『長安志』の寺觀・祠廟を類編し、隋唐の寺觀と宋金元の興廢を補う。",
        "history": "唐代の大寺・道觀から宋金元の改修・廢絶までを記す。",
        "people_glossary": "抽出83項目（寺觀83）。",
    },
    "卷之六": {
        "title": "卷之六：山水・川谷・泉渠・陂澤",
        "summary": "華山・終南山・太一山・太白山・驪山・藍田山・秦嶺などの山、涇水・渭水・滻水・灃水・潏水・澇水・霸水などの水、龍首渠・黄渠・清明渠・漕渠・白渠・鄭國渠などの泉渠、永安陂・渼陂・焦穫澤などの陂澤潭泊を収録する。",
        "relation": "『長安志』の山川記事を類編し、水利・渠道の沿革を詳述する。",
        "history": "秦漢の鄭國渠・白渠から隋唐の龍首渠・黄渠、宋金元の改修までを記す。",
        "people_glossary": "抽出46項目（山21・水7・渠12・陂澤6）。",
    },
    "卷之七": {
        "title": "卷之七：橋渡・原・關塞・驛郵・故城闕・古跡",
        "summary": "灞橋・中渭橋・東渭橋・西渭橋などの橋渡、少陵原・樂游原・畢原・高陽原・細柳原・龍首原などの原、潼關・函谷關・子午關・藍田關・駱谷關・桃林塞・崤塞の關塞、鎮・堡・驛・坡・堆・堰、故城・闕、坑儒谷・馬嵬・石鼓・石麒麟・石鯨・織女石などの古跡を収録する。",
        "relation": "『長安志』の橋・原・關塞・古跡を類編し、唐宋以降の驛制・城址を補う。OCR破損が多く原文ママ表記で対応。",
        "history": "秦漢の關塞・故城から唐宋の驛・城址、元代の古跡認識までを記す。",
        "people_glossary": "抽出48項目（橋4・原13・關塞5・鎮6・驛6・堡2・闕6・古跡6）。",
    },
    "卷之八": {
        "title": "卷之八：山陵冢墓・紀異・辨惑・數目故事",
        "summary": "漢・唐の帝陵・陪葬陵・冢墓、梓樹・忖留神・哭泉・藻簾・刧灰・報珠・天狗星・舞馬・鬼市・蟠龍石・仙蜕骨などの紀異、蝦蟆陵・韓信冢・司馬冢・十姨廟・雁塔影・音聲樹などの辨惑、三朝・三輔・三秦・三館・三軍・三川・四關・五陵・六爻・八水・十二門・十二廐・二十四嶽・百二山河の數目故事を収録する。",
        "relation": "『長安志』の陵墓・古跡考証を類編し、宋代以降の考証・辨惑を加える。",
        "history": "周漢唐の陵墓と、後代の地名訛伝を辨じる。",
        "people_glossary": "抽出175項目（陵62・冢5・墓35・紀異32・辨惑19・數目故事22）。",
    },
    "卷之九": {
        "title": "卷之九：勝遊・華清宮・雜題",
        "summary": "韋曲・塔坡・韓莊・牛頭寺・華嚴寺・杜曲・興教寺・蓮花洞・御宿川・南五臺・百塔・翠微宮・太一谷・子午谷・蒙溪などの勝遊、老君殿・七聖殿・長生殿・明珠殿・四聖殿・飛霜殿・朝元閣・重明閣などの華清宮殿閣、渭城・樊川・曲江・興慶池・雁塔・杏園・輞川・太白山などの雜題を収録する。",
        "relation": "『長安志』の勝遊・華清宮記事を類編し、唐詩・宋金元詩の題詠を多数補う。",
        "history": "唐の華清宮の盛衰と、宋金元の游覧・題詠を記す。",
        "people_glossary": "抽出84項目（勝遊41・華清宮31・雜題12）。",
    },
    "卷之十": {
        "title": "卷之十：石刻",
        "summary": "周石鼓文・詛楚文・繹山碑・石經・孔子廟堂碑・九成宮醴泉銘・唐三藏聖教序・顔氏家廟碑・御史臺精舍碑・昭陵六馬贊・李晟神道碑・段秀實神道碑・臧氏七碑・圭峰定慧禪師碑・慈恩雁塔唐賢題名・金重修府學碑・大元三皇廟碑・宋鑑山先生神道碑など、長安周辺の石刻・碑帖の所在と書者を記録する。",
        "relation": "『長安志』にはない石刻情報を大量に補う巻で、駱天驤が六十年にわたり跋渉・抄録した目録。",
        "history": "周秦漢魏から隋唐、宋金元に至る石刻の存佚と移転を記す。",
        "people_glossary": "抽出128項目（周秦漢魏11・法帖9・隋唐碑刻75・宋金元33）。",
    },
}


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def line_ref(lid: str) -> str:
    return f'<button type="button" class="line-ref" data-jump-line="{esc(lid)}">{esc(lid)}</button>'


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_data() -> dict:
    d = {}
    d["tr"] = load_json(ROOT / "和訳" / "類編長安志_和訳.json")
    d["comparison"] = load_json(ROOT / "原文" / "comparison_changanzhi.json")
    d["notes"] = load_json(ROOT / "原文" / "校注.json")
    d["extracts"] = {}
    for label in VOLUME_LABELS:
        fn = EXTRACT_FILES[label]
        if fn not in d["extracts"]:
            d["extracts"][fn] = load_json(ROOT / "解説" / fn)
    d["gis_files"] = {}
    for label in VOLUME_LABELS:
        fn = GIS_FILES[label]
        if fn not in d["gis_files"]:
            d["gis_files"][fn] = load_json(ROOT / "解説" / fn)
    return d


def collect_gis(data: dict) -> dict:
    """全GIS対応表を統合する。entries は refs から巻を判定し、坊は全て卷之二に属する。"""
    per_vol_entries = {lb: [] for lb in VOLUME_LABELS}
    fang_entries = []
    # 巻の行範囲
    ranges = {}
    for p in data["tr"]["stats"]["per_volume"]:
        ranges[p["label"]] = (int(p["first_line_id"][1:]), int(p["last_line_id"][1:]))

    def vol_of_ref(lid: str):
        n = int(lid[1:])
        for lb, (a, b) in ranges.items():
            if a <= n <= b:
                return lb
        return None

    all_entries = []
    seen_files = set()
    for label in VOLUME_LABELS:
        fn = GIS_FILES[label]
        if fn in seen_files:
            continue
        seen_files.add(fn)
        g = data["gis_files"][fn]
        for e in g.get("entries", []):
            refs = e.get("refs", [])
            v = None
            for r in refs:
                v = vol_of_ref(r)
                if v:
                    break
            if label == "卷首":
                v = "卷之一"  # 巻首・卷一合同の対応表は卷之一カードにまとめて表示
            elif v is None:
                v = label
            rec = dict(e)
            rec["_vol"] = v
            all_entries.append(rec)
            per_vol_entries[v].append(rec)
        if g.get("fang_entries"):
            for e in g["fang_entries"]:
                rec = dict(e)
                rec["_vol"] = "卷之二"
                rec.setdefault("category", "坊")
                rec.setdefault("refs", ["L0116", "L0117"])
                rec.setdefault("note", "")
                fang_entries.append(rec)
                per_vol_entries["卷之二"].append(rec)

    flat = all_entries + fang_entries
    counts = Counter(e["status"] for e in flat)
    return {"all": all_entries, "fang": fang_entries, "flat": flat,
            "per_vol": per_vol_entries, "counts": counts}


def stat_table(rows: list[tuple[str, str]]) -> str:
    out = ['<table class="stat-table"><tbody>']
    for k, v in rows:
        out.append(f"<tr><th>{esc(k)}</th><td>{v}</td></tr>")
    out.append("</tbody></table>")
    return "".join(out)


def gis_links_for(items: list[dict], status: str) -> str:
    """GIS の対応/推定項目を、地図へのリンク付きで列挙する。"""
    if not items:
        return ""
    lis = []
    for e in items:
        name = esc(e["name"])
        gid = esc(e.get("gis_id", ""))
        refs = "".join(line_ref(r) for r in e.get("refs", [])[:3])
        badge = ""
        if status == STATUS_INFER:
            badge = ' <span class="ev-badge ev-infer">推定（要確認）</span>'
        note = ""
        if status == STATUS_INFER and e.get("note"):
            note = f' <span class="note-basis">{esc(e["note"])}</span>'
        lis.append(
            f'<li><a class="gis-item-link" href="{GIS}" target="_blank" rel="noopener" '
            f'title="唐長安ミクロGIS {gid}">{name}</a>'
            f'<span class="gis-id-inline">{gid}</span>{badge}'
            f' <span class="entity-mini-refs">参照 {refs}</span>{note}</li>'
        )
    return '<ul class="linked-list gis-linked-list">' + "".join(lis) + "</ul>"


def volume_card(label: str, data: dict, gis: dict) -> dict:
    p = next(x for x in data["tr"]["stats"]["per_volume"] if x["label"] == label)
    info = VOLUME_INFO[label]
    cmp_row = next((v for v in data["comparison"]["per_volume"] if v["title"] == VOLUME_FULL[label]), None)
    cmp8 = cmp_row["exact_8gram"]["rate_percent"] if cmp_row else 0.0
    cmpf = cmp_row["fuzzy_4gram_clause"]["rate_percent"] if cmp_row else 0.0

    notes_n = p["notes"]
    # 抽出: 卷首は卷之一と合同なので、卷首カードでは数字を出さず卷一へ案内
    ex_file = EXTRACT_FILES[label]
    ex = data["extracts"][ex_file]
    if label == "卷首":
        extract_line = (f'抽出は卷之一と合同で <strong>{ex["total"]}項目</strong>'
                        f'（人物・地名・施設・用語・書名、<code>{esc(ex_file)}</code>）。詳細は卷之一カードと人物・用語カードを参照。')
        gis_line = 'GIS対応表も卷之一と合同（巻首・卷一 10件）。詳細は卷之一カードを参照。'
        matches, infers, fang_matches = [], [], []
    else:
        cats = "・".join(f"{k} {v}" for k, v in ex.get("counts", {}).items())
        names_all = "、".join(i["name"] for i in ex["items"])
        extract_line = (
            f'抽出 <strong>{ex["total"]}項目</strong>（{esc(cats)}）。'
            f'<details class="extract-details"><summary>抽出項目の名前を表示</summary>'
            f'<div class="extract-names">{esc(names_all)}</div></details>'
        )
        ve = gis["per_vol"][label]
        matches = [e for e in ve if e["status"] == STATUS_MATCH]
        infers = [e for e in ve if e["status"] == STATUS_INFER]
        none_n = sum(1 for e in ve if e["status"] == STATUS_NONE)
        fang_matches = [e for e in ve if e.get("category") == "坊" and e["status"] == STATUS_MATCH] if label == "卷之二" else []
        fang_none = [e for e in ve if e.get("category") == "坊" and e["status"] == STATUS_NONE] if label == "卷之二" else []
        basic_n = sum(1 for e in ve if e.get("category") != "坊" or label != "卷之二")
        # counts excluding fang for clean display
        base_entries = [e for e in ve if not (label == "卷之二" and e.get("category") == "坊")]
        bm = sum(1 for e in base_entries if e["status"] == STATUS_MATCH)
        bi = sum(1 for e in base_entries if e["status"] == STATUS_INFER)
        bn = sum(1 for e in base_entries if e["status"] == STATUS_NONE)
        gis_line = f'GIS対応（本表）: 対応 <strong>{bm}</strong>・推定同定（要確認） <strong>{bi}</strong>・未収録 <strong>{bn}</strong>。'
        if label == "卷之二":
            gis_line += (f' 坊は105件中 対応 <strong>{len(fang_matches)}</strong>・未収録 <strong>{len(fang_none)}</strong>'
                         f'（GISの坊109件と照合）。')

    parts = []
    parts.append(
        f'<p><span class="ev-badge ev-source">原文根拠</span> '
        f'{esc(info["summary"])}（{line_ref(p["first_line_id"])}〜{line_ref(p["last_line_id"])}・全{p["lines_total"]}行／翻訳対象{p["translate_target_lines"]}行・訳文{p["translation_chars"]:,}字）</p>'
    )
    parts.append('<h4 class="card-subhead">概要</h4>')
    parts.append(
        f'<p>{esc(info["title"])}。{esc(info["summary"])}</p>'
    )
    parts.append('<h4 class="card-subhead">『長安志』との関係</h4>')
    parts.append(
        f'<p><span class="ev-badge ev-other">他史料</span> {esc(info["relation"])} '
        f'機械的比較では、本巻の漢字のうち『長安志』と8文字連続で一致する割合は {cmp8}%／'
        f'4文字句のゆるい一致は {cmpf}%（原文/comparison_changanzhi.json）。'
        '『長安志』と重なる部分は二次編纂として区別し、駱天驤の増補（「新説曰」など）と宋代以前の引用を混同しない。</p>'
    )
    parts.append('<h4 class="card-subhead">地理・抽出項目・GIS</h4>')
    parts.append(f'<p>{extract_line}</p>')
    parts.append(f'<p>{gis_line}</p>')
    if label != "卷首":
        if matches:
            parts.append(f'<p class="gis-list-head"><strong>GIS対応（{len(matches)}件）</strong> — 唐長安ミクロGISで確認</p>')
            parts.append(gis_links_for(matches, STATUS_MATCH))
        if infers:
            parts.append(f'<p class="gis-list-head"><strong>推定同定（要確認・{len(infers)}件）</strong> — 原文の文脈・別名からの推定で、確定ではない</p>')
            parts.append(gis_links_for(infers, STATUS_INFER))
        if fang_matches:
            parts.append(
                f'<p class="gis-list-head"><strong>坊の対応（{len(fang_matches)}坊）</strong> — '
                f'<a href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGIS</a> の坊データと名称一致。'
                f'未収録 {len(fang_none)}坊はGISに対応項目がない。</p>'
            )
            fang_names = "、".join(f'{e["name"]}（{e["gis_id"]}）' for e in fang_matches[:20])
            more = "ほか" if len(fang_matches) > 20 else ""
            parts.append(f'<p class="fang-names">{esc(fang_names)}{more}</p>')
        if not matches and not infers and label not in ("卷首",):
            parts.append(f'<p><a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISで対応施設を探す ↗</a></p>')
    parts.append('<h4 class="card-subhead">変遷</h4>')
    parts.append(f'<p><span class="ev-badge ev-source">原文根拠</span> {esc(info["history"])}</p>')
    parts.append('<h4 class="card-subhead">人物・用語</h4>')
    parts.append(f'<p><span class="ev-badge ev-source">原文根拠</span> {esc(info["people_glossary"])} '
                 f'校注は本巻 {notes_n} 件（原文表示内に「校注」バッジで表示）。</p>')
    parts.append('<h4 class="card-subhead">出典</h4>')
    parts.append(
        f'<p><span class="ev-badge ev-other">他史料</span> 出典は識典古籍『類編長安志』CADAL02086789（機械OCR・暫定底本／'
        f'底本未確定）。本巻の訳文は原文1行＝和訳1行（{p["translated_lines"]}/{p["translate_target_lines"]}行）。'
        f'詳細は<a href="#card-source">出典・底本・ライセンス</a>を参照。</p>'
    )
    body = "".join(parts)
    return {
        "id": f"vol-{VOLUME_LABELS.index(label)+1:02d}",
        "category": "volume",
        "badge": "巻別",
        "title": info["title"],
        "row_range": [p["first_line_id"], p["last_line_id"]],
        "body_html": body,
        "foot": [
            {"label": "巻頭へ", "line": p["first_line_id"]},
            {"label": "巻末へ", "line": p["last_line_id"]},
            {"label": "出典カードへ", "line": p["first_line_id"]},
        ],
    }


def extraction_card(category: str, title: str, card_id: str, intro: str) -> dict | None:
    items = [i for i in EXTRACTION_ITEMS if i["category"] == category]
    if not items:
        return None
    lis = []
    for it in items:
        reading = f'（{esc(it["reading"])}）' if it.get("reading") else ""
        refs = "".join(line_ref(r) for r in it.get("refs", [])[:3])
        lis.append(
            f'<li><span class="entity-mini-name">{esc(it["name"])}</span>{reading} '
            f'<span class="entity-mini-desc">{esc(it.get("description", ""))}</span> '
            f'<span class="entity-mini-refs">参照 {refs}</span></li>'
        )
    body = (
        f'<p><span class="ev-badge ev-source">原文根拠</span> {intro}</p>'
        f'<p>収録：<strong>{len(items)}項目</strong></p>'
        '<ul class="card-list-plain">' + "".join(lis) + "</ul>"
    )
    return {"id": card_id, "category": "glossary", "badge": "用語・地名", "title": title,
            "body_html": body}


def build_cards(data: dict) -> dict:
    tr = data["tr"]
    st = tr["stats"]
    gis = collect_gis(data)
    gcounts = gis["counts"]
    notes = data["notes"]["notes"]
    note_by_vol = Counter(n["volume"] for n in notes)
    ex_total = sum(data["extracts"][fn]["total"] for fn in data["extracts"])
    gis_total = len(gis["flat"])
    gis_match = gcounts.get(STATUS_MATCH, 0)
    gis_infer = gcounts.get(STATUS_INFER, 0)
    gis_none = gcounts.get(STATUS_NONE, 0)

    cards = []

    # --- 巻別カード（先頭に置き、行クリック追従の一致先にする） ---
    for label in VOLUME_LABELS:
        cards.append(volume_card(label, data, gis))

    # --- 概要 ---
    line_count = sum(p["lines_total"] for p in st["per_volume"])
    cards.append({
        "id": "ov-01", "category": "overview", "badge": "概要",
        "title": "類編長安志とは：元・駱天驤が『長安志』を類編し増補した長安地誌",
        "body_html": (
            '<p><span class="ev-badge ev-source">原文根拠</span> '
            f'巻頭題記に「京兆路儒學教授駱天驤纂編、開成路儒學教授薛延年校正」とあり（{line_ref("L0001")}〜{line_ref("L0021")}）、'
            '元の駱天驤（飛卿、藏齋遺老）が全10巻として編んだ長安の地誌である。宋敏求『長安志』を分類改編し、'
            '坊・宮殿・寺觀・山川・古跡に宋金元の沿革を補う。巻十は石刻の目録で、他の巻と性格が異なる。</p>'
            '<p><span class="ev-badge ev-other">他史料</span> 元貞2年（1296）成書。現存する版本は明・清の抄本類で、'
            '本ページは識典古籍の機械OCRテキスト（CADAL02086789）を暫定底本とする。底本は未確定であり、'
            '標準的な学術底本は黄永年点校本（中華書局1990／三秦出版社2006／中華書局2025）とされるが未入手のため未使用。</p>'
            '<p><span class="ev-badge ev-infer">推定</span> 各条の同定・地望・人物比定には推定を含む。'
            'GIS対応の「推定同定（要確認）」は確定ではない。</p>'
            '<div class="comm-callout"><strong>読み方：</strong>左の本文は原文1行＝和訳1行。行をクリック（または Enter）すると原文が開く。'
            '巻末の目録・證題・州県図・題記は翻訳対象外として原文のみを示す。文字サイズ・表示モード・巻切替は上部のツールで操作できる。</div>'
        ),
        "foot": [{"label": "巻首へ", "line": "L0001"}, {"label": "目録の始まりへ", "line": "L0011"}],
    })
    cards.append({
        "id": "ov-02", "category": "overview", "badge": "規模",
        "title": f'構成と規模：全2,131行・翻訳対象2,083行・訳文{st["translation_chars"]:,}字・校注137件',
        "body_html": (
            f'<p><span class="ev-badge ev-source">確定値</span> 原文全{line_count:,}行（巻見出し11行＋本文2,120行）。'
            f'うち翻訳対象{st["total_translated_lines"]:,}行（見出し11・巻頭題記9・散文2,063）を原文1行＝和訳1行で訳し、'
            f'訳文は{st["translation_chars"]:,}字。翻訳対象外は48行（目録・證題41行・州県図ラベル2行・巻末題記5行）。'
            f'校注は137件（卷首18・卷一12・卷二42・卷三23・卷四27・卷五9・卷六6）。</p>'
            + stat_table([
                ("巻数", "全11巻（卷首＋卷之一〜卷之十）"),
                ("原文行数", f"{line_count:,}行"),
                ("翻訳対象", f"{st['total_translated_lines']:,}行"),
                ("翻訳対象外", "48行（原文保持のみ）"),
                ("訳文字数", f"{st['translation_chars']:,}字"),
                ("校注", f"{st['notes_total']}件"),
                ("抽出項目", f"{ex_total}項目（10ファイル）"),
                ("GIS対応", f"{gis_total}件（本表788＋坊105）"),
            ])
            + '<p><span class="ev-badge ev-other">他史料</span> 検証は scripts/validate.py が行対応・原文照合・確定値・表示件数・旧数値なし・公開範囲を確認する。</p>'
        ),
        "foot": [{"label": "卷之一の冒頭へ", "line": "L0010"}, {"label": "卷之十の冒頭へ", "line": "L2022"}],
    })
    cards.append({
        "id": "ov-03", "category": "overview", "badge": "凡例",
        "title": "表示の凡例：原文ママ・OCR補読・訳者補足・校注の区別",
        "body_html": (
            '<p><span class="ev-badge ev-source">原文根拠</span> 本ページの表示は次のように区別している。</p>'
            '<ul class="linked-list">'
            '<li><span class="mama-note">〔原文ママ〕</span>（灰色）＝OCR原文の誤字・脱字・崩れを、原文のまま示した箇所。</li>'
            '<li><span class="ocr-supp">〔　〕</span>（橙色）＝訳者がOCRの欠字・誤字を補読・推定した箇所。</li>'
            '<li><span class="tr-gloss">（　）</span>（青色）＝訳文を読みやすくするための訳者補足・説明的な括弧。</li>'
            '<li><span class="note-id">校注 N001</span>（橙線）＝原文の異同・欠字・同定についての校注137件。行をクリックすると原文の下に表示される。</li>'
            '<li><span class="excluded-badge">翻訳対象外・原文保持のみ</span>＝目録・證題41行・州県図ラベル2行・巻末題記5行。訳文は付けず原文のみを示す。</li>'
            '</ul>'
            '<p>原文の文字・人名・地名は書き換えていない。底本・校注の詳細は<a href="#card-source">出典・底本・ライセンス</a>を参照。</p>'
        ),
    })

    # --- 『長安志』との関係 ---
    tot = data["comparison"]["totals"]
    e8 = tot["exact_ngram_both_directions"]["8"]["leibian_in_changanzhi"]["rate_percent"]
    f4 = tot["fuzzy_4gram_clause_leibian_vs_changanzhi"]["rate_percent"]
    cards.append({
        "id": "rel-01", "category": "relation", "badge": "『長安志』",
        "title": "『長安志』との関係：分類改編と増補、重なる部分は二次編纂として区別する",
        "body_html": (
            '<p><span class="ev-badge ev-other">他史料</span> 本書は北宋・宋敏求『長安志』（20巻）を分類改編し、'
            '坊・宮殿・寺觀・山川・古跡に宋金元の変遷を増補した二次編纂である。原文には「長安志曰」「新説曰」など出典・按語の標識が頻出する。</p>'
            f'<p><span class="ev-badge ev-source">原文根拠</span> 漢字のみを抽出した機械比較（原文/comparison_changanzhi.json）では、'
            f'『類編長安志』本文のうち「長安志」と8文字連続で一致する割合は {e8}%、'
            f'4文字句のゆるい一致は {f4}%であった。一致しない部分には、駱天驤の増補・宋金元の記事・石刻情報・詩文が含まれる。</p>'
            + stat_table([
                ("比較対象", "『類編長安志』識典古籍OCR と 宋敏求『長安志』巻1〜20"),
                ("『類編長安志』漢字数", f"{tot['leibian_han_chars']:,}字"),
                ("8文字連続一致率", f"{e8}%"),
                ("4文字句ゆる一致率", f"{f4}%"),
                ("巻別8文字一致率", "卷之六 27.93% 〜 卷之十 0.03%（卷之九 0.68%）"),
            ])
            + '<p><span class="ev-badge ev-infer">推定</span> 「新説曰」は駱天驤の按語とされるが、引用元の特定できない箇所やOCR崩れもある。'
            '重複部分を『長安志』由来と断ずる場合は、原文の標識と照合して判断する必要がある。</p>'
            '<p>各巻カードの「『長安志』との関係」に、巻ごとの機械比較の数値を示した。</p>'
        ),
        "foot": [{"label": "駱天驤の引へ", "line": "L0002"}, {"label": "卷之一の沿革へ", "line": "L0053"}],
    })

    # --- 地理・GIS ---
    rows = []
    for label in VOLUME_LABELS:
        ve = gis["per_vol"][label]
        if label == "卷首":
            continue
        base = [e for e in ve if not (label == "卷之二" and e.get("category") == "坊")]
        m = sum(1 for e in base if e["status"] == STATUS_MATCH)
        i = sum(1 for e in base if e["status"] == STATUS_INFER)
        n = sum(1 for e in base if e["status"] == STATUS_NONE)
        rows.append(f"<tr><th>{esc(label)}</th><td>{len(base)}</td><td>{m}</td><td>{i}</td><td>{n}</td></tr>")
    fang_m = sum(1 for e in gis["fang"] if e["status"] == STATUS_MATCH)
    fang_n = sum(1 for e in gis["fang"] if e["status"] == STATUS_NONE)
    cards.append({
        "id": "geo-01", "category": "geography", "badge": "地理・GIS",
        "title": f"地理とGIS対応の全体像：抽出{ex_total}項目、GIS{gis_total}件（対応{gis_match}・推定同定{gis_infer}・未収録{gis_none}）",
        "body_html": (
            f'<p><span class="ev-badge ev-source">原文根拠</span> 抽出{ex_total}項目と、唐長安ミクロGIS既存データ'
            f'（施設700件・区域10・坊109）との対応表{gis_total}件（本表788＋坊105）を根拠とする。</p>'
            + stat_table([
                ("GIS対応 総数", f"{gis_total}件（本表788・坊105）"),
                ("対応", f"{gis_match}件（本表85・坊76）"),
                ("推定同定（要確認）", f"{gis_infer}件（本表のみ）"),
                ("未収録", f"{gis_none}件（本表694・坊29）"),
            ])
            + '<table class="stat-table"><thead><tr><th>巻</th><th>本表</th><th>対応</th><th>推定</th><th>未収録</th></tr></thead><tbody>'
            + "".join(rows)
            + f'<tr><th>卷之二（坊）</th><td>105</td><td>{fang_m}</td><td>0</td><td>{fang_n}</td></tr>'
            '</tbody></table>'
            f'<p><span class="ev-badge ev-infer">推定</span> 「推定同定（要確認）」は原文の文脈・別名からの推定であり、確定ではない。'
            f'対応・推定の一覧は各巻カードにリンク付きで示す。</p>'
            f'<p><a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISを開く ↗</a></p>'
        ),
        "foot": [{"label": "卷二の坊名へ", "line": "L0116"}],
    })
    infer_items = [e for e in gis["all"] if e["status"] == STATUS_INFER]
    if infer_items:
        cards.append({
            "id": "geo-02", "category": "geography", "badge": "推定同定",
            "title": f"推定同定（要確認）{len(infer_items)}件：文脈・別名からの推定で、確定ではない",
            "body_html": (
                '<p><span class="ev-badge ev-infer">推定</span> 次の項目はGISの名称と原文が完全一致せず、'
                '文脈・別名から推定したものである。GISへ結びつける場合は原文と照合し、要確認と扱う。</p>'
                + '<ul class="card-list-plain">'
                + "".join(
                    f'<li><span class="entity-mini-name">{esc(e["name"])}</span> '
                    f'<span class="gis-id-inline">{esc(e["gis_id"])}</span> '
                    f'<span class="entity-mini-refs">参照 {"".join(line_ref(r) for r in e["refs"][:2])}</span>'
                    f'<br><span class="entity-mini-desc">{esc(e.get("note", ""))}</span></li>'
                    for e in infer_items
                )
                + '</ul>'
                f'<p><a class="gis-link-btn" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISで確認する ↗</a></p>'
            ),
        })

    # --- 変遷 ---
    cards.append({
        "id": "his-01", "category": "history", "badge": "変遷",
        "title": "変遷の見方：周秦漢の都から隋唐の都城、宋金元の沿革へ",
        "body_html": (
            '<p><span class="ev-badge ev-source">原文根拠</span> 本書は周の鎬京・秦の咸陽・漢の長安城から、'
            '隋の大興城・唐の長安城を経て、宋金元の京兆府・安西路に至る長安の変遷を各巻で扱う。'
            '巻之一は州県の沿革、巻之二は都城と宮殿、巻之三〜九は施設・山川・古跡の沿革、巻十は石刻の存佚を記す。</p>'
            '<p><span class="ev-badge ev-other">他史料</span> 原文の「新説曰」は駱天驤（元）の按語・増補とされ、'
            '金・元の制度や地名（安西路・恒州・郿州など）を伝える。宋代までの引用と元代の増補を区別して読む必要がある。</p>'
            '<p><span class="ev-badge ev-infer">推定</span> 沿革の年代・比定にはOCR崩れや誤字に由来する疑義がある。'
            '校注137件は原文の該当行に表示している。</p>'
            '<div class="comm-callout"><strong>例：</strong>唐の京兆府は金代に京兆府、元代に安西路となる（卷之一）。'
            '唐の坊名は漢・隋の里坊とは異なる（卷之二）。唐代の寺觀は宋金元に改修・廢絶する（卷之五）。</div>'
        ),
        "foot": [{"label": "州境の記事へ", "line": "L0089"}, {"label": "元の安西路へ", "line": "L0089"}],
    })

    # --- 人物・用語・地名・書名（巻首・卷一の抽出から） ---
    ppl = extraction_card("人物", "人物", "ppl-01",
                          "抽出データ（抽出_巻首巻一.json）の区分「人物」から、駱天驤・宋敏求・漢高祖・婁敬・張良・趙廣漢・韓愈らを立項する。各項の「参照」から本文の行へ移動できる。")
    cards.append({
        "id": "ppl-01", "category": "people", "badge": "人物",
        "title": f"人物：巻首・卷一に登場する{sum(1 for i in EXTRACTION_ITEMS if i['category']=='人物')}項目",
        "body_html": ppl["body_html"] if ppl else "",
    })
    for cat, cid, title, intro in [
        ("用語", "gloss-01", "用語：三輔・京兆尹・新説など", "巻首・卷一の抽出データから、制度・地理の用語を立項する。"),
        ("地名", "gloss-02", "地名：長安・關中・京兆府・州県", "巻首・卷一の抽出データから、長安と関中の地名・州県を立項する。"),
        ("書名", "gloss-03", "書名：『長安志』『三輔黄圖』『史記』など", "巻首・卷一の抽出データから、本書が引用する書名を立項する。"),
    ]:
        c = extraction_card(cat, title, cid, intro)
        if c:
            cards.append(c)

    # --- 校注・OCR ---
    notes_by_vol = []
    for label in VOLUME_LABELS:
        n = note_by_vol.get(VOLUME_FULL[label], 0)
        if n:
            notes_by_vol.append(f"{label} {n}件")
    sample = notes[:4] + notes[-2:]
    cards.append({
        "id": "note-01", "category": "source", "badge": "校注・OCR",
        "title": f"校注とOCR疑義：{len(notes)}件の校注と〔原文ママ〕〔　〕の扱い",
        "body_html": (
            f'<p><span class="ev-badge ev-source">原文根拠</span> 校注は{len(notes)}件（{"・".join(notes_by_vol)}）。'
            '原文の文字・人名・地名は書き換えず、異同・不詳は校注として原文表示の下に示す。'
            '訳文中の〔原文ママ〕はOCRのまま、〔　〕は訳者によるOCR補読・推定である。</p>'
            '<p><span class="ev-badge ev-other">他史料</span> 底本は未確定のため、識典古籍の機械OCRを暫定底本とし、'
            '必要に応じて他本（中華典藏など）の情報を校注の根拠に記した。校注の確度は高・中・低で示す。</p>'
            '<ul class="card-list-plain note-list">'
            + "".join(
                f'<li><span class="note-id">{esc(n["id"])}</span>{line_ref(n["line_id"])} '
                f'<span class="note-type">{esc(n["type"])}</span> '
                f'{esc(n["original"])} → {esc(n["reading"])}<br>'
                f'<span class="note-basis">{esc(n["translation_note"])}</span></li>'
                for n in sample
            )
            + '</ul>'
            '<p>全件は各行の原文表示内に「校注」バッジ付きで表示している。</p>'
        ),
    })

    # --- 出典・ライセンス ---
    cards.append({
        "id": "source", "category": "source", "badge": "出典",
        "title": "出典・底本・ライセンス：識典古籍OCR（暫定底本・底本未確定）と黄永年点校本",
        "body_html": (
            '<p><span class="ev-badge ev-other">他史料</span> <strong>原文の出典：</strong>'
            '識典古籍（www.shidianguji.com）『類編長安志』CADAL02086789 の機械OCRテキスト。'
            '<a href="https://www.shidianguji.com/zh/book/CADAL02086789" target="_blank" rel="noopener">書誌ページ ↗</a>'
            '（取得日 2026-12-29）。画面に「文字爲機器OCR結果，使用前注意核對原圖」と表示があり、OCR誤字・脱字・段落の乱れが多い。</p>'
            '<p><strong>底本（版本）：未確定。</strong> 識典古籍の書誌には版本・所蔵館の表示がない。'
            '標準的な学術底本は黄永年点校本『類編長安志』（中華書局1990／三秦出版社2006／中華書局2025）とされるが、'
            '当プロジェクトでは入手していないため使用していない。今回は識典古籍OCRを暫定底本として整形し、原文は書き換えていない。</p>'
            '<p><strong>利用条件：</strong>原典（元・駱天驤、1296年成書）はパブリックドメイン。'
            '識典古籍のOCRテキストのプラットフォーム利用規約は未確認のため、出典（識典古籍・書名・書誌ID・URL・取得日）を明記して使用している。'
            'OCRテキストの権利帰属は未確認であり、公開前に利用条件の確認が必要である。</p>'
            '<p><strong>本ページの成果物：</strong>和訳・解説・解説カード・ページデザイン・OGP画像は '
            '<a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a> '
            'で提供する（詳細は LICENSE を参照）。和訳・解説にはAIによる翻訳を含むため、正確な内容は原文を参照されたい。</p>'
            '<p><strong>関連リンク：</strong><a href="../長安志/map/index.html" target="_blank" rel="noopener">唐長安ミクロGIS ↗</a>／'
            '<a href="../史書.html">史書ポータル</a></p>'
        ),
        "foot": [{"label": "巻首（序）へ", "line": "L0002"}, {"label": "卷之十（石刻）へ", "line": "L2024"}],
    })

    categories = [
        {"key": "all", "label": "すべて"},
        {"key": "volume", "label": "巻別", "badge": "巻別", "css": "cat-volume"},
        {"key": "overview", "label": "概要", "badge": "概要", "css": "cat-intro"},
        {"key": "relation", "label": "『長安志』", "badge": "『長安志』", "css": "cat-relation"},
        {"key": "geography", "label": "地理・GIS", "badge": "地理・GIS", "css": "cat-geo"},
        {"key": "history", "label": "変遷", "badge": "変遷", "css": "cat-history"},
        {"key": "people", "label": "人物", "badge": "人物", "css": "cat-people"},
        {"key": "glossary", "label": "用語・地名", "badge": "用語・地名", "css": "cat-glossary"},
        {"key": "source", "label": "出典・校注", "badge": "出典", "css": "cat-source"},
    ]
    return {
        "version": "1.0",
        "source_note": "scripts/build_cards.py が抽出968項目・GIS対応表893件・和訳統計・比較データ・校注137件から生成。手作業で編集しない。",
        "banner": {
            "badge": "元・駱天驤『類編長安志』（全10巻＋卷首）",
            "title": "『類編長安志』は何を語るか——『長安志』を類編し、宋金元まで補った長安の地誌",
            "desc": ("元の駱天驤が宋敏求『長安志』を分類改編し、坊・宮殿・寺觀・山川・古跡・石刻に宋金元の沿革を補った全10巻。"
                     "原文2,131行・翻訳対象2,083行を原文1行＝和訳1行で示し、校注137件・抽出968項目・GIS対応893件を収録。"
                     "底本は識典古籍OCR（暫定・底本未確定）で、黄永年点校本が標準底本とされる。"),
        },
        "categories": categories,
        "cards": cards,
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    global EXTRACTION_ITEMS
    data = load_data()
    EXTRACTION_ITEMS = data["extracts"]["抽出_巻首巻一.json"]["items"]
    doc = build_cards(data)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    gis = collect_gis(data)
    print(f"生成: {OUT}")
    print(f"カード: {len(doc['cards'])}枚 {dict(Counter(c['category'] for c in doc['cards']))}")
    print(f"抽出: {sum(v['total'] for v in data['extracts'].values())}項目 / GIS: {len(gis['flat'])}件 {dict(gis['counts'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
