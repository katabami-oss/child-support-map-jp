#!/bin/bash
# 国土数値情報 行政区域データ（N03, 2025年1月1日時点）を都道府県ごとに取得し、
# 市区町村（政令市は区）ごとにまとめて軽くする。出力: $1/pXX.json
set -euo pipefail
OUT="${1:?出力フォルダ}"; WORK="${2:-$OUT/_n03}"
mkdir -p "$OUT" "$WORK"
for i in $(seq -w 1 47); do
  [ -f "$OUT/p$i.json" ] && continue
  z="$WORK/$i.zip"
  [ -f "$z" ] || curl -sf -m 600 -o "$z" "https://nlftp.mlit.go.jp/ksj/gml/data/N03/N03-2025/N03-20250101_${i}_GML.zip"
  rm -rf "$WORK/$i"; unzip -q -o "$z" -d "$WORK/$i"
  src=$(ls "$WORK/$i"/N03-20250101_${i}.geojson)
  npx -y mapshaper@0.6.102 "$src" -filter 'N03_007 != null' \
    -dissolve N03_007 copy-fields=N03_001,N03_004,N03_005 \
    -simplify 3% keep-shapes -o format=geojson precision=0.0001 "$OUT/p$i.json" >/dev/null 2>&1
  rm -rf "$WORK/$i"
  echo "$i done"
done
