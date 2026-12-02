"""障害児支援マップのデータを組み立てる。

入力（README.md の「作り方」の手順で取得）:
  --wam   WAM NET 障害福祉サービス等情報公表システム オープンデータの CSV を置いたフォルダ
          （063 児童発達支援, 064 医療型児童発達支援, 065 放課後等デイサービス,
            066 居宅訪問型児童発達支援, 067 保育所等訪問支援, 070 障害児相談支援）
  --juki  総務省 住民基本台帳 年齢階級別人口（市区町村別・総計）の xlsx
  --geo   国土数値情報 行政区域を加工した都道府県別 GeoJSON（p01.json〜p47.json）を置いたフォルダ
出力: --out に data/, geo/, csv/ と index.json
"""
import argparse, csv, glob, json, os, re, collections, unicodedata
import openpyxl

PREFS = ["北海道","青森県","岩手県","宮城県","秋田県","山形県","福島県","茨城県","栃木県","群馬県","埼玉県","千葉県","東京都","神奈川県","新潟県","富山県","石川県","福井県","山梨県","長野県","岐阜県","静岡県","愛知県","三重県","滋賀県","京都府","大阪府","兵庫県","奈良県","和歌山県","鳥取県","島根県","岡山県","広島県","山口県","徳島県","香川県","愛媛県","高知県","福岡県","佐賀県","長崎県","熊本県","大分県","宮崎県","鹿児島県","沖縄県"]
SVC = ["児童発達支援", "放課後等デイサービス", "保育所等訪問支援", "居宅訪問型児童発達支援", "障害児相談支援"]
# 2024年4月の制度改正で医療型児童発達支援は児童発達支援に一元化。残っている指定は児童発達支援として数える
SVC_ALIAS = {"医療型児童発達支援": "児童発達支援"}
# WAM NET の住所の書き方が住民基本台帳と違うもの
ADDR_ALIAS = {"八丈島八丈町": "八丈町"}
# 番地の欄の末尾に電話番号が混ざっている行がある。電話番号は配らないので取り除く
PHONE_TAIL = re.compile(r"0\d{1,4}-\d{1,4}-\d{4}$")
# 地図の範囲から外す離島（沖縄県の宮古・八重山・大東、鹿児島県の奄美・トカラ・三島）
FAR_ISLANDS = {"47207", "47214", "47357", "47358", "47375", "47381", "47382",
               "46222", "46303", "46304", "46523", "46524", "46525", "46527", "46529", "46530", "46531", "46532", "46533", "46534", "46535"}
META = {"creator": "方喰 醇（katabami-oss）", "note": "非公式。国・自治体・厚生労働省・総務省・国土交通省・独立行政法人福祉医療機構が作成・確認したものではない",
        "license": "CC BY 4.0（https://creativecommons.org/licenses/by/4.0/）。WAM由来部分は障害福祉サービス等情報公表システム利用規約（PDL1.0準拠）に従う",
        "source": ["障害福祉サービス等情報公表システム（https://www.wam.go.jp/content/wamnet/pcpub/top/sfkopendata/）2026年9月末時点のオープンデータをもとに方喰 醇作成",
                   "「【総計】令和8年住民基本台帳年齢階級別人口（市区町村別）」（総務省）（https://www.soumu.go.jp/main_content/000892953.xlsx）を加工して作成",
                   "「国土数値情報（行政区域データ）」（国土交通省）（https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-N03-2025.html）をもとに方喰 醇作成"]}
RATE_COLS = ["通所件数（児童発達支援＋放課後等デイサービス）", "通所件数 子ども（0〜19歳）1万人あたり"]


def split_pref(addr):
    for p in PREFS:
        if addr.startswith(p):
            return p, addr[len(p):]
    raise ValueError(addr)


def load_juki(path):
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = rows[1]
    cols = [head.index(h) for h in ("0歳～4歳", "5歳～9歳", "10歳～14歳", "15歳～19歳")]
    out = {}
    for r in rows[3:]:
        if r[3] != "計" or not r[2] or r[2] == "-":
            continue
        out[(r[1], r[2])] = {"code": str(r[0])[:5], "child": sum(int(r[c]) for c in cols), "total": int(r[4])}
    return out


def rnd(x):
    return [rnd(y) for y in x] if isinstance(x[0], list) else [round(x[0], 4), round(x[1], 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wam", required=True); ap.add_argument("--juki", required=True)
    ap.add_argument("--geo", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--asof", default="2026-09-30"); ap.add_argument("--popasof", default="2026-01-01")
    a = ap.parse_args()
    juki = load_juki(a.juki)
    for d in ("data", "geo", "csv"):
        os.makedirs(os.path.join(a.out, d), exist_ok=True)

    rows = []
    for p in sorted(glob.glob(os.path.join(a.wam, "csvdownload0*.csv"))):
        # 元データにもとから入っている U+FFFD（判読できない文字）は、慣例どおり〓で表す
        rows += [{k: (v or "").replace("\ufffd", "〓") for k, v in r.items()} for r in csv.DictReader(open(p, encoding="utf-8-sig"))]
    unmatched = collections.Counter()
    by_pref = collections.defaultdict(list)
    for r in rows:
        pref, muni = split_pref(r["事業所住所（市区町村）"])
        key = (pref, ADDR_ALIAS.get(muni, muni))
        if key not in juki:
            unmatched[key] += 1
            continue
        by_pref[pref].append((juki[key]["code"], r))

    index, check = [], {"wam_rows": len(rows), "unmatched": {f"{k[0]}{k[1]}": v for k, v in unmatched.items()}}
    for i, pref in enumerate(PREFS, 1):
        pc = f"{i:02d}"
        g = json.load(open(os.path.join(a.geo, f"p{pc}.json"), encoding="utf-8"))
        shapes = collections.defaultdict(list)
        names = {}
        for f in g["features"]:
            code = f["properties"].get("N03_007")
            if not code:
                continue
            gm = f["geometry"]
            polys = [gm["coordinates"]] if gm["type"] == "Polygon" else gm["coordinates"]
            shapes[code] += [rnd(pl) for pl in polys]
            names[code] = (f["properties"].get("N03_004") or "") + (f["properties"].get("N03_005") or "")
        munis = {v["code"]: {"code": v["code"], "name": k[1], "child": v["child"], "c": [0] * len(SVC)}
                 for k, v in juki.items() if k[0] == pref and v["code"] in shapes}
        pts = {}
        for code, r in by_pref[pref]:
            svc = SVC.index(SVC_ALIAS.get(r["サービス種別"], r["サービス種別"]))
            if code not in munis:
                check.setdefault("no_shape", collections.Counter())[f"{pref}{code}"] += 1
                continue
            munis[code]["c"][svc] += 1
            key = "|".join([r["事業所番号"], code, unicodedata.normalize("NFKC", r["事業所の名称"]), unicodedata.normalize("NFKC", r["事業所住所（番地以降）"])])
            p = pts.setdefault(key, {"n": r["事業所の名称"], "m": code, "a": PHONE_TAIL.sub("", r["事業所住所（番地以降）"]).strip(),
                                     "lat": round(float(r["事業所緯度"]), 5), "lon": round(float(r["事業所経度"]), 5), "s": [], "cap": {}})
            p["s"].append(svc)  # 元データの行ごと。下の dots では重複をまとめる
            if r["定員"].strip().isdigit():
                p["cap"][str(svc)] = int(r["定員"])
        ml = sorted(munis.values(), key=lambda m: m["code"])
        for m in ml:  # 東京都の島しょ部は本土と離れすぎて地図が読めなくなるため、地図からだけ外す
            # 地図に描かない市区町村（順位と表には載せる）。値は画面に出す理由
            if m["child"] == 0:
                m["off"] = "人口0"  # 北方領土の村
            elif (pref == "東京都" and m["code"] >= "13360") or m["code"] in FAR_ISLANDS:
                m["off"] = "離島"  # 本土から遠く、地図が小さくなりすぎるため
        # 事業所ごとの名称・住所・位置は配らない（2026-12-02 方針）。市区町村別の件数だけを出す
        # 事業所は点の位置（緯度経度を小数3桁＝約100mに丸める）とサービスの添字だけを出す。名称・住所・定員は配らない。
        # 点は事業所（番号・名称・番地）ごとに1つで、同じサービスの重複行は1つにまとめる。件数は munis の c を正とする
        dots = [[round(p["lat"], 3), round(p["lon"], 3), p["m"], sorted(set(p["s"]))] for p in pts.values()]
        json.dump({**META, "pref": pref, "code": pc, "asof": a.asof, "popasof": a.popasof, "svc": SVC, "munis": ml, "dots": dots},
                  open(os.path.join(a.out, "data", f"{pc}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        json.dump([{"code": c, "name": names[c], "p": shapes[c]} for c in sorted(shapes) if c in munis],
                  open(os.path.join(a.out, "geo", f"{pc}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(a.out, "csv", f"{pc}.csv"), "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["全国地方公共団体コード", "都道府県", "市区町村"] + SVC + ["子ども人口（0〜19歳）", RATE_COLS[0], RATE_COLS[1], "事業所データ時点", "人口時点"])
            for m in ml:
                tsu = m["c"][0] + m["c"][1]
                w.writerow([m["code"], pref, m["name"]] + m["c"] + [m["child"], tsu, round(tsu / m["child"] * 1e4, 1) if m["child"] else "", a.asof, a.popasof])
        tot = [sum(m["c"][k] for m in ml) for k in range(len(SVC))]
        child = sum(m["child"] for m in ml)
        index.append({"code": pc, "pref": pref, "munis": len(ml), "c": tot, "child": child})
    json.dump({**META, "asof": a.asof, "popasof": a.popasof, "svc": SVC, "prefs": index}, open(os.path.join(a.out, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(a.out, "csv", "prefectures.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["都道府県コード", "都道府県"] + SVC + ["子ども人口（0〜19歳）", RATE_COLS[0], RATE_COLS[1], "事業所データ時点", "人口時点"])
        for p in index:
            w.writerow([p["code"], p["pref"]] + p["c"] + [p["child"], p["c"][0] + p["c"][1], round((p["c"][0] + p["c"][1]) / p["child"] * 1e4, 1), a.asof, a.popasof])
    check["counted"] = sum(sum(p["c"]) for p in index)
    print(json.dumps(check, ensure_ascii=False, default=dict, indent=1))


if __name__ == "__main__":
    main()
