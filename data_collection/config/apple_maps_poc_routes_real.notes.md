# 実在地点による2件の診断用CSV

作成日: 2026-09-30

`apple_maps_poc_routes_real.csv` は元の140件をコピーし、`fukuoka-07` と `fukuoka-15` だけを変更したもの。残り138件は生成雛形のままで、正式評価用の140経路ではない。

| ケース | 出発 | 到着 | 高速条件 | scenario |
|---|---|---|---|---|
| fukuoka-07 | 福岡市役所 | 福岡市科学館（六本松） | 可 | urban |
| fukuoka-15 | 福岡市役所 | 福岡市科学館（六本松） | 回避 | highway_avoided |

両ケースで同じ地点を使用して、ETAと高速回避Directionsを比較する。市街地の近距離区間で、一般道による接続が期待できる候補として選定した。山間部の試験ではないため、07のscenarioはmountainからurbanへ変更した。

## 座標の根拠

- 福岡市役所: `33.590000,130.401667`。[福岡市公式の位置情報](https://facts.city.fukuoka.lg.jp/data/position/)の北緯33度35分24秒・東経130度24分6秒（世界測地系）を十進数へ換算。
- 福岡市科学館: `33.577410,130.378231`。[科学館公式アクセス案内](https://www.fukuokacity-kagakukan.jp/use/traffic_guide.html)の「Google Mapでみる」リンクの施設座標 `33.5774099,130.3782313` を小数6桁へ丸めたもの。所在地は福岡市中央区六本松4-2-1。

いずれも施設代表点であり、車両入口を実地確認した座標ではない。科学館は専用駐車場なしと案内している。今回の用途は経路取得の診断で、駐車可能性の評価ではない。

## 確認状況

- 実在施設・座標の出典: 確認済み。
- CSV構文と対象2件の抽出: dry-run確認済み。
- Apple Mapsアプリでの自動車経路表示・高速回避経路: 未確認。
- Apple Maps Server APIでの取得: 未実施。
- アプリ比較時間: 未測定のため空欄。推測値は入力していない。

アプリで確認するためのリンク:

- [fukuoka-07: 自動車経路](https://maps.apple.com/directions?source=33.590000,130.401667&destination=33.577410,130.378231&mode=driving)
- [fukuoka-15: 高速回避の自動車経路](https://maps.apple.com/directions?source=33.590000,130.401667&destination=33.577410,130.378231&mode=driving&avoid=highways)

アプリ側の出発・到着地点と高速回避設定も確認する。リンクを用意したことは、アプリ上の経路表示やAPIの高速回避成功を確認したことにはならない。

## 次の診断

リポジトリルートで、有効なAPPLE_MAPS_ACCESS_TOKENを設定したセッションから実行する。

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/config/apple_maps_poc_routes_real.csv \
  --route-ids fukuoka-07,fukuoka-15 \
  --output data_collection/output/real-check01.jsonl \
  --summary data_collection/output/real-check01-summary.json \
  --serve-review
```

出力が既に存在する場合は両方のファイル名を変更する。まずsuccess_countが2になるかを確認する。比較値などが未入力で部分抽出のため、全体判定のPASSは目的としない。
