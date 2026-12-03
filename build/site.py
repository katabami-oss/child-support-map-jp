"""build.py の出力から静的ページを書き出す。
使い方: python build/site.py <サイトのフォルダ> [公開URL]
"""
import html, json, os, sys

SITE = sys.argv[1]
BASE = (sys.argv[2] if len(sys.argv) > 2 else "https://katabami-oss.github.io/child-support-map-jp/").rstrip("/") + "/"
T = open(os.path.join(os.path.dirname(__file__), "template.html.tmpl"), encoding="utf-8").read()
IDX = json.load(open(os.path.join(SITE, "index.json"), encoding="utf-8"))
SVC = IDX["svc"]
REGIONS = [("北海道・東北", "01", "07"), ("関東", "08", "14"), ("中部", "15", "23"), ("近畿", "24", "30"), ("中国", "31", "35"), ("四国", "36", "39"), ("九州・沖縄", "40", "47")]
UNOFF = "非公式。国・自治体・厚生労働省・総務省・国土交通省・独立行政法人福祉医療機構が作成・確認したものではない。"
SOURCES = [
    "障害福祉サービス等情報公表システム（https://www.wam.go.jp/content/wamnet/pcpub/top/sfkopendata/）2026年9月末時点のオープンデータをもとに方喰 醇作成",
    "「【総計】令和8年住民基本台帳年齢階級別人口（市区町村別）」（総務省）（https://www.soumu.go.jp/main_content/000892953.xlsx）を加工して作成",
    "「国土数値情報（行政区域データ）」（国土交通省）（https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-N03-2025.html）をもとに方喰 醇作成",
]


def jdate(s, end=False):
    y, m, d = s.split("-")
    return f"{y}年{int(m)}月末" if end else f"{y}年{int(m)}月{int(d)}日"


ASOF, POPASOF = jdate(IDX["asof"], True), jdate(IDX["popasof"])
e = html.escape


def options(cur):
    o = ['<option value="">全国（都道府県の比較）</option>']
    for name, a, b in REGIONS:
        o.append(f'<optgroup label="{name}">')
        for p in IDX["prefs"]:
            if a <= p["code"] <= b:
                o.append(f'<option value="{p["code"]}"{" selected" if p["code"] == cur else ""}>{p["pref"]}</option>')
        o.append("</optgroup>")
    return "".join(o)


def tsu(m):
    return m["c"][0] + m["c"][1]


def rate(n, child):
    return n / child * 1e4 if child else 0


def fr(r):
    return "0" if r == 0 else f"{r:.1f}"


def stat(label, val, unit, small=""):
    return f'<div><span>{e(label)}</span><strong>{e(val)}</strong><em>{e(unit)}</em>' + (f'<small>{e(small)}</small>' if small else "") + "</div>"


def short(n):
    import re
    return re.sub(r"^.+?郡(?=.)", "", n)


def fill(t, **kw):
    for k, v in kw.items():
        t = t.replace("{{" + k + "}}", v)
    return t


def jsonld(name, desc, url, csv_path, json_path, area):
    return json.dumps({
        "@context": "https://schema.org", "@type": "Dataset", "@id": url, "url": url, "name": name,
        "description": "個人が作成した非公式のデータ。" + desc,
        "inLanguage": "ja", "spatialCoverage": area, "temporalCoverage": IDX["asof"],
        "keywords": ["障害児支援", "児童発達支援", "放課後等デイサービス", "保育所等訪問支援", "障害児相談支援", "オープンデータ", area],
        "creator": {"@type": "Person", "name": "方喰 醇", "alternateName": "katabami-oss", "url": "https://github.com/katabami-oss"},
        "license": ["https://creativecommons.org/licenses/by/4.0/", "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0"],
        "isAccessibleForFree": True,
        "variableMeasured": [f"{s}の指定件数" for s in SVC] + ["子ども人口（0〜19歳）", "子ども1万人あたり指定件数"],
        "isBasedOn": ["https://www.wam.go.jp/content/wamnet/pcpub/top/sfkopendata/",
                      "https://www.soumu.go.jp/main_content/000892953.xlsx",
                      "https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-N03-2025.html"],
        "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": BASE + csv_path},
                         {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE + json_path}],
    }, ensure_ascii=False)


pages = [BASE]
for p in IDX["prefs"]:
    d = json.load(open(os.path.join(SITE, "data", f"{p['code']}.json"), encoding="utf-8"))
    ms = [m for m in d["munis"] if m["child"] and not m.get("off")]
    rt = lambda m: rate(tsu(m), m["child"])
    lo, hi = min(ms, key=rt), max(ms, key=rt)
    zeros = [m for m in ms if rt(m) == 0]
    lo_txt = f"0件 {len(zeros)}市区町村" if len(zeros) > 1 else f"最少 {lo['name']}"
    tot, ch = sum(tsu(m) for m in d["munis"]), sum(m["child"] for m in d["munis"])
    h1 = f'{e(p["pref"])}の通所支援'
    stats = (stat(f'{p["pref"]}全体', fr(rate(tot, ch)), "件", "子ども1万人あたり") + stat("件数", f"{tot:,}", "件")
             + stat("最多", fr(rt(hi)), "件", short(hi["name"]))
             + (stat("0件の市区町村", str(len(zeros)), "か所") if len(zeros) > 1 else stat("最少", fr(rt(lo)), "件", short(lo["name"]))))
    sub = f'通所（児童発達支援＋放課後等デイサービス）｜子ども＝0〜19歳｜事業所 {ASOF}・人口 {POPASOF}'
    rows = "".join(
        f'<tr><td data-l="コード">{m["code"]}</td><td data-l="市区町村">{e(m["name"])}</td>'
        + "".join(f'<td class="n" data-l="{s}">{m["c"][i]}</td>' for i, s in enumerate(SVC))
        + f'<td class="n" data-l="子ども人口">{m["child"]:,}</td><td class="n" data-l="通所 1万人あたり">{f"{rate(tsu(m), m["child"]):.1f}" if m["child"] else "—"}</td></tr>'
        for m in d["munis"])
    table = ('<table class="stack"><caption>'
             f'{e(p["pref"])}の市区町村別 指定件数と子ども人口（事業所 {ASOF}時点・人口 {POPASOF}現在）。通所＝児童発達支援＋放課後等デイサービス、子ども＝0〜19歳</caption><thead><tr><th>全国地方公共団体コード</th><th>市区町村</th>'
             + "".join(f'<th class="n">{s}</th>' for s in SVC) + '<th class="n">子ども人口（0〜19歳）</th><th class="n">通所 1万人あたり件数</th></tr></thead><tbody>' + rows + "</tbody></table>")
    title = f'{p["pref"]}の障害児支援マップ（非公式）｜子ども1万人あたり指定件数'
    desc = f'{p["pref"]}の{len(d["munis"])}市区町村ごとに、児童発達支援・放課後等デイサービスなど障害児支援の指定件数を子ども（0〜19歳）1万人あたりで比較。事業所 {ASOF}時点。'
    url = f'{BASE}p/{p["code"]}/'
    pages.append(url)
    out = fill(T, TITLE=e(title), DESC=e("個人作成の非公式マップ。" + desc), CANON=url, ROOT="../../", PCODE=p["code"], OPTIONS=options(p["code"]), H1=h1, SUB=e(sub), STATS=stats,
               CSV_TITLE="市区町村別データ（CSV）", ASOF=ASOF, POPASOF=POPASOF, CSV=f'../../csv/{p["code"]}.csv', JSON=f'../../data/{p["code"]}.json', TABLE=table,
               JSONLD=jsonld(title, desc, url, f'csv/{p["code"]}.csv', f'data/{p["code"]}.json', p["pref"]))
    os.makedirs(os.path.join(SITE, "p", p["code"]), exist_ok=True)
    open(os.path.join(SITE, "p", p["code"], "index.html"), "w", encoding="utf-8").write(out)

# 全国ページ
ps = sorted(IDX["prefs"], key=lambda p: -rate(tsu(p), p["child"]))
mx = rate(tsu(ps[0]), ps[0]["child"])
T_ALL = sum(tsu(p) for p in ps); C_ALL = sum(p["child"] for p in ps)
rank = "".join(
    f'<a class="row" href="p/{p["code"]}/index.html" style="text-decoration:none"><b>{p["pref"]}</b><span class="bar" style="width:{rate(tsu(p), p["child"]) / mx * 100:.1f}%"></span>'
    f'<span class="num">{fr(rate(tsu(p), p["child"]))}</span><span class="num">{tsu(p):,}</span></a>' for p in ps)
lo_p, hi_p = ps[-1], ps[0]
main = (f'<div class="stats">{stat("全国", fr(rate(T_ALL, C_ALL)), "件", "子ども1万人あたり")}{stat("件数", f"{T_ALL:,}", "件")}'
        f'{stat("最多", fr(rate(tsu(hi_p), hi_p["child"])), "件", hi_p["pref"])}{stat("最少", fr(rate(tsu(lo_p), lo_p["child"])), "件", lo_p["pref"])}</div>'
        f'<p class="sub">通所（児童発達支援＋放課後等デイサービス）｜子ども＝0〜19歳｜事業所 {ASOF}・人口 {POPASOF}｜都道府県を選ぶと市区町村別の地図</p>'
        f'<div class="rankhead"><span>都道府県</span><span></span><span class="num">1万人あたり</span><span class="num">件数</span></div>{rank}'
        f'<div class="dl"><a href="csv/prefectures.csv" download>都道府県別データ（CSV）</a><a href="llms.txt">llms.txt</a></div>')
TOPDESC = f"全国の障害児支援（児童発達支援・放課後等デイサービス・保育所等訪問支援・居宅訪問型児童発達支援・障害児相談支援）の指定件数を、都道府県・市区町村ごとに子ども（0〜19歳）1万人あたりで比較する地図とデータ。指標は指定件数÷子ども人口×1万。事業所 {ASOF}時点、人口 {POPASOF}現在。"
top = fill(T, TITLE="障害児支援マップ（非公式）｜都道府県・市区町村別の指定件数", DESC=e("個人作成の非公式マップ。" + TOPDESC), CANON=BASE, CSV_TITLE="都道府県別データ（CSV）",
           ROOT="./", PCODE="", OPTIONS=options(""), H1='障害児支援の通所支援　<span class="nw">都道府県別</span>', ASOF=ASOF, POPASOF=POPASOF, CSV="csv/prefectures.csv", JSON="index.json",
           JSONLD=jsonld("障害児支援マップ（非公式） 都道府県別の指定件数と子ども人口", TOPDESC, BASE, "csv/prefectures.csv", "index.json", "日本"))
a, b = top.index("<!--MAIN-->"), top.index("<!--/MAIN-->")
top = top[:a] + main + top[b:]
open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(top)

llms = [f"# 障害児支援マップ（非公式）", "",
        f"> 全国の障害児支援事業所（{'・'.join(SVC)}）の指定件数を、都道府県・市区町村ごとに子ども（0〜19歳）1万人あたりで比較するデータと地図。事業所は{ASOF}時点、人口は{POPASOF}現在。サイト: {BASE}", "",
        "指標: 指定件数÷子ども人口（0〜19歳）×10000。CSVの率の列は通所（児童発達支援＋放課後等デイサービス）。1か所で複数サービスを行う事業所はサービスごとに1件。元データの重複行もそのまま1件ずつ。市区町村は事業所の住所で集計（政令市は区単位）。医療型児童発達支援の指定は児童発達支援に含める。", "",
        "## ページ", f"- [全国（都道府県の比較）]({BASE})", f"- {BASE}p/{{都道府県コード2桁}}/ : 都道府県ごとの地図・順位・表（例 [茨城県]({BASE}p/08/)）。?i=サービス（tsusho, jihatsu, houde, houmon, soudan, all）・?m=市区町村コード で表示の状態を指定できる", "",
        "## データ", f"- [都道府県別CSV]({BASE}csv/prefectures.csv): 都道府県ごとの指定件数・子ども人口・通所の1万人あたり件数"]
llms += [f'- [{p["pref"]} 市区町村別CSV]({BASE}csv/{p["code"]}.csv)' for p in IDX["prefs"]]
llms += [f"- [index.json]({BASE}index.json): 都道府県ごとの集計。prefs[]: code, pref, munis（市区町村数）, c（svc の添字順の指定件数）, child（0〜19歳人口）",
         f"- [data/08.json]({BASE}data/08.json) など data/{{都道府県コード2桁}}.json: 市区町村別の件数と事業所の点",
         f"- [geo/08.json]({BASE}geo/08.json) など geo/{{都道府県コード2桁}}.json: 市区町村の境界（code, name, p＝簡略化した多角形の配列 [経度, 緯度]）", "",
         "## JSONの形（data/XX.json）",
         "- svc: サービス名の配列。添字 0 児童発達支援 / 1 放課後等デイサービス / 2 保育所等訪問支援 / 3 居宅訪問型児童発達支援 / 4 障害児相談支援",
         "- munis[]: code（全国地方公共団体コード5桁）, name, child（0〜19歳人口）, c（svc の添字順の指定件数。件数はこれを使う）, off（あれば地図に描かない。値は理由で「離島」か「人口0」）",
         "- dots[]: 事業所ごとの点 [緯度, 経度, 市区町村コード, svc の添字の配列]。緯度経度は小数3桁（約100m）に丸めた表示用の値。同じ事業所の重複行は1つにまとめるので、件数の集計には使わない。丸めた結果、同じ座標に複数の点が重なることがある",
         "- 事業所の名称・住所・定員は収録しない。事業所を探すときは WAM NET の障害福祉サービス等情報検索（https://www.wam.go.jp/sfkohyoout/）を使う",
         "- creator・license・source・note: 作成者・ライセンス・出典・非公式の断り", "",
         "## 出典"] + [f"- {s}" for s in SOURCES] + ["",
         "## ライセンス", f"- コード: MIT（[LICENSE]({BASE}LICENSE)）", f"- データ: CC BY 4.0（[DATA-LICENSE.md]({BASE}DATA-LICENSE.md)）。WAM由来部分は障害福祉サービス等情報公表システム利用規約（PDL1.0準拠）に従う。再配布するときは上の出典を表示する", "- 作成: 方喰 醇（katabami-oss）", "",
         "## 注意", f"- {UNOFF}", "- 市区町村の境界をまたぐ利用は反映していない。値は目安。"]
open(os.path.join(SITE, "llms.txt"), "w", encoding="utf-8").write("\n".join(llms) + "\n")
open(os.path.join(SITE, "sitemap.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"  <url><loc>{u}</loc></url>\n" for u in pages) + "</urlset>\n")
open(os.path.join(SITE, ".nojekyll"), "w").close()
print("pages", len(pages))
