# 障害児支援マップ（非公式）

公開先: https://katabami-oss.github.io/child-support-map-jp/

全国の障害児支援事業所（児童発達支援・放課後等デイサービス・保育所等訪問支援・居宅訪問型児童発達支援・障害児相談支援）の指定件数を、都道府県・市区町村ごとに子ども（0〜19歳）1万人あたりで比べる静的サイト。

- 都道府県ページ: `p/{都道府県コード2桁}/`（例 `p/08/` 茨城県）
- 表示の状態はURLに入る: `?i=jihatsu`（サービス）・`?m=08220`（市区町村の団体コード）
- データ: `csv/`（市区町村別・都道府県別）、`data/`（市区町村別の件数）、`llms.txt`
- 事業所は地図の点（緯度経度を約100mに丸めた位置とサービス種別）だけ。名称・住所・定員は収録しない（探すときは WAM NET の障害福祉サービス等情報検索）

## 作り方

```
# 1. 元データを取る
#   WAM NET オープンデータ（2026年9月末時点）の 063 064 065 066 067 070 を展開して wam/ に置く
#     https://www.wam.go.jp/content/wamnet/pcpub/top/sfkopendata/
#   総務省 住民基本台帳 年齢階級別人口（市区町村別・総計）令和8年1月1日 → juki.xlsx
#     https://www.soumu.go.jp/main_content/000892953.xlsx
# 2. 境界（国土数値情報 N03 2025年版）を取得して軽くする（node と npx が要る）
build/fetch_geo.sh geo-src
# 3. データとページを書き出す（python3 と openpyxl が要る）
python3 build/build.py --wam wam --juki juki.xlsx --geo geo-src --out .
python3 build/site.py . https://katabami-oss.github.io/child-support-map-jp/
```

## 数え方

- 指標 = 指定件数 ÷ 子ども人口（0〜19歳）× 10,000
- 1か所で複数サービスを行う事業所は、サービスごとに1件
- 市区町村は事業所の住所で集計（政令市は区単位）。境界をまたぐ利用は反映しない
- 医療型児童発達支援の指定（2024年4月に児童発達支援へ一元化）は児童発達支援として数える
- 東京都の島しょ部は地図からだけ外し、順位と表には載せる

## 出典とライセンス

- 出典と加工の内容、データのライセンスは DATA-LICENSE.md
- コード（HTML・CSS・JS・Python）: MIT（LICENSE）。コードのライセンスはデータに及ばない
- ビルドに mapshaper（MPL-2.0）を使う。このリポジトリでは配布しない
- 作成: 方喰 醇（katabami-oss）。非公式。国・自治体・厚生労働省・総務省・国土交通省・独立行政法人福祉医療機構が作成・確認したものではない。

## 公開時の注意

- `.nojekyll` を置いているので、GitHub Pages は Markdown を変換しない（DATA-LICENSE.md はそのまま配信される）
- プロジェクトサイトでは robots.txt が効かないので置かない。sitemap.xml は置く
- `build/template.html.tmpl` はページのひな形（拡張子を .tmpl にして、公開先でページとして扱われないようにしている）
- CSV・JSON を再配布するときは DATA-LICENSE.md の出典を表示する
