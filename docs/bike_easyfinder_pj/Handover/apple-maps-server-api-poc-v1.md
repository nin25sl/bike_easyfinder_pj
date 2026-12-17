---
title: Apple Maps Server API POC v1
published: 2026-09-27
description: Apple Mapsを移動時間Providerとして採用するための実行可能なPOCと判定記録
tags: [mvp, apple-maps, poc, provider]
category: Handover
draft: false
---

# Apple Maps Server API POC v1

## 現在の判定

**FAIL（高速道路回避の必須要件に不適合）**。[DirectionsAvoid](https://developer.apple.com/documentation/applemapsserverapi/directionsavoid)は `Tolls` のみを受け付ける。以前記載した `Highways` は対応値ではなかった。`Tolls` では無料高速を含む高速道路回避を指定できないため、手動レビューだけで採用PASSにはできない。比較値・性能は診断資料として測定する。

初回の雛形測定は127/140件成功、単一呼び出しp95=1342.64msだった。2026-09-30に国土地理院を出典とする140経路・70往復ペア・14性能グループを準備し、利用者の承認で比較元をApple Maps Webへ変更した。ネイティブアプリとの同等性と規約・Privacy・経路の手動レビューは未確認。v1地点資料の佐賀県外の同名郵便局はv2で修正し、旧証跡は保持している。

再実施ではWeb比較140件の入力と実API140/140件の取得が完了。5候補性能は14グループ各20回、280/280試行成功し、グループ別p95は最大1729.455ms。高速可70件の比較誤差は中央値0.65%、p95 7.78%。高速不可は比較条件が異なるため正式な誤差ゲートへ採用しない。詳細とレビュー記録へのリンクは [再実施結果](apple-maps-poc-reexecution-20260930.md) を参照する。

## 実装したPOC

- `data_collection/scripts/apple_maps_poc.py`: 九州7県各20件、合計140件の入力検証、API呼出、匿名化した測定結果、合否集計。
- `data_collection/config/apple_maps_poc_routes.csv`: 140件の入力雛形。座標は試験生成値なので、実走行候補とApple Mapsアプリの表示時間へ置換・入力してから正式評価する。
- 高速利用可はETA、不可の診断にはDirectionsの `avoid=Tolls` を使用する。高速道路回避に相当しないことを必須FAILとして明示し、Web版の高速回避との誤差を正式な同条件比較として採用しない。
- HTTPステータスを保持したエラー分類、入力条件ハッシュ、実行・観測ID、比較日時、県別・endpoint別集計、往復差分、PASS/FAIL/PENDINGの理由を記録する。token、生レスポンス、座標入りURLは保存しない。
- ローカル確認画面は測定時のDirections応答から経路線・案内を表示し、形状はメモリ上で最大15分だけ保持する。単独再取得は別観測として識別する。
- 手動レビューJSONと保存済みJSONLから、APIを呼ばずに再集計できる。旧結果は診断専用で、正式PASSの証跡にはしない。
- 高速可・不可それぞれ5候補の往復時間と往路経路を最大5並列・全体4秒期限で測定する。正常時は1試行あたり高速可11回、高速不可10回。正式評価は各グループ20試行以上。

## 実行方法

詳細な準備、入力編集、実行、結果確認、終了処理は [Apple Maps Server API POC 実行手順書 v1](../Procedure/apple-maps-server-api-poc-execution-procedure-v1.md) を参照する。

Apple Developer AccountでMaps ID・秘密鍵を用意し、`server_api` scopeの認証JWTから `/v1/token` で短期access tokenを取得する。短期tokenを環境変数へ設定して次を実行する。

```powershell
cd data_collection
$env:APPLE_MAPS_ACCESS_TOKEN = "<short-lived access token>"
python scripts/apple_maps_poc.py --cases config/apple_maps_poc_routes.csv
```

入力だけの検証は資格情報なしで実行できる。

```powershell
python scripts/apple_maps_poc.py --cases config/apple_maps_poc_routes.csv --dry-run
```

## 合格判定

- 7県各20件以上、合計140件以上。
- API成功率99%以上。
- Apple Mapsアプリ表示時間との誤差が中央値15%以内、p95 30%以内。
- 高速不可ケースで有料高速利用0件。`hasTolls=false`だけでは高速不使用を証明できないため、経路形状を目視照合する。
- 往路・復路の非対称性を組にしたケースで確認する。
- 推薦相当の最大5候補について、API処理全体のp95が4秒以内。
- Privacy、利用規約、帰属、25,000 calls/day/teamの枠をレビューする。

schema v2ではmanual 2項目を固定falseにせず、実行・入力・結果・観測の一致するレビュー記録から判定する。未確認はPENDING、明確な不合格はFAIL。各県の全シナリオ・最低1往復ペア・比較メタデータも正式評価に必要。有料道路フラグと単一呼び出し時間は診断指標とし、高速回避の目視レビューと5候補性能を必須ゲートにする。最終証跡を本記録へ追記する。

## 残作業

1. [ADR-002](adr-002-routing-provider-highway-avoidance.md) をレビューし、高速道路回避要件を維持して代替Providerを比較するかを決める。現行ProviderのFAILは手動レビューで解消しない。
2. 必要な経路・往復・規約・Privacy・帰属・利用枠の手動レビューを、実際に確認できた観測について記録する。今回の高速不可70件・往復70ペア・規約等4項目はPENDINGのまま。期限切れ経路の再取得は別観測とする。
3. DBなどを含む推薦API全体の性能検証は別途実施する。今回の280試行はProvider処理のみの測定。

## 仕様根拠

- Apple Maps Server APIはJWT認証を使い、Server API用scopeは `server_api`。
- ETAは1回につき最大10目的地、交通手段はMVPで `Automobile`。
- Directionsは `avoid` を受け付ける。
- Apple Maps Server APIとMapKit JSの合算枠は1チーム1日25,000 service calls。

参照: [Apple Maps Server API](https://developer.apple.com/documentation/applemapsserverapi)、[ETA endpoint](https://developer.apple.com/documentation/applemapsserverapi/-v1-etas)、[Directions endpoint](https://developer.apple.com/documentation/applemapsserverapi/-v1-directions)、[token生成](https://developer.apple.com/documentation/applemapsserverapi/-v1-token)
