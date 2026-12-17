---
title: Apple Maps Server API POC 実行手順書 v1
published: 2026-09-27
updated: 2026-09-30
description: schema v2による診断、同条件比較、経路レビュー、5候補性能測定、採否判定
tags: [mvp, apple-maps, poc, procedure]
category: Procedure
draft: false
---

# Apple Maps Server API POC 実行手順書 v1

## 2026-09-30の訂正と自動測定

**Server APIでは高速道路回避を指定できない。** [DirectionsAvoidの公式仕様](https://developer.apple.com/documentation/applemapsserverapi/directionsavoid)の対応値は `Tolls` のみ。以前の `avoid=Highways` という実装・説明は誤りで、診断用リクエストを `avoid=Tolls` に修正した。有料道路回避は無料高速も含む高速道路回避と同義ではなく、合理的な代替経路がない場合は有料道路を返す可能性もある。必須ゲート `highway_avoidance_supported` は高速不可ケースを含む評価ではFAILとなり、手動レビューで上書きしない。

利用者の承認により、今回の比較元は**Apple Maps Web / Google Chrome**。ネイティブアプリと同等であるとは扱わない。Web版の高速回避とServer APIの有料道路回避は条件が違うため、高速不可の誤差は診断値である。`comparison_by_policy` で高速可・不可を分けて確認する。

実在地点は国土地理院の住所検索を出典とする `apple_maps_poc_locations_v2.json`、測定入力は `apple_maps_poc_routes_formal_v2.csv` を使用する。v1では佐賀の三瀬郵便局が同名の県外施設だったため、v2で修正し、生成時に自治体コードと県の一致を検証する。旧CSV・結果は保存し、v1は再測定に使用しない。建物の代表座標であり、車両の出入口やシナリオに合う実際の道路種別は手動レビューが必要。

自動収集・測定のコマンド例（出力は毎回別名にする）。固定出発日時はCSVに記録した `2026-10-01T01:00:00Z`（日本時間10月1日10時）。この日時を過ぎた再実施では生成スクリプトで未来日時の新しいCSVを作り、比較値も再収集する。

macOS / zsh:

```zsh
.venv/bin/python -m pip install -e 'data_collection[test,poc]'
.venv/bin/python data_collection/scripts/collect_apple_maps_web_baselines.py \
  --cases data_collection/config/apple_maps_poc_routes_formal_v2.csv \
  --output data_collection/output/web03.csv \
  --evidence data_collection/output/web03.jsonl --concurrency 2
.venv/bin/python data_collection/scripts/run_apple_maps_poc_campaign.py \
  --cases data_collection/output/web03.csv \
  --benchmark-config data_collection/config/apple_maps_poc_benchmark_v2.json \
  --outdir data_collection/output/campaign03 \
  --team-id '<Team ID>' --key-id '<Key ID>' --key-path '<秘密鍵のローカルパス>' \
  --benchmark-repeats 20 --serve-review
```

PowerShell（Chromeの実行ファイルを明示）:

```powershell
.\.venv\Scripts\python.exe -m pip install -e 'data_collection[test,poc]'
.\.venv\Scripts\python.exe data_collection/scripts/collect_apple_maps_web_baselines.py `
  --cases data_collection/config/apple_maps_poc_routes_formal_v2.csv `
  --output data_collection/output/web03.csv `
  --evidence data_collection/output/web03.jsonl --concurrency 2 `
  --chrome 'C:\Program Files\Google\Chrome\Application\chrome.exe'
.\.venv\Scripts\python.exe data_collection/scripts/run_apple_maps_poc_campaign.py `
  --cases data_collection/output/web03.csv `
  --benchmark-config data_collection/config/apple_maps_poc_benchmark_v2.json `
  --outdir data_collection/output/campaign03 `
  --team-id '<Team ID>' --key-id '<Key ID>' --key-path '<秘密鍵のローカルパス>' `
  --benchmark-repeats 20 --serve-review
```

Web収集の `--resume-evidence` は入力条件ハッシュが一致する成功記録だけを再利用する。失敗をAPI値で穴埋めしない。campaignは比較値が揃ってから、長距離28件の対照確認、14グループ×20試行のProvider性能、140件の個別測定を行い、`summary.json` と未記入の `review.json` を生成する。`highway-contrasts.json` の道路名は診断上の手掛かりで、人による確認済み証跡ではない。tokenはローカル秘密鍵から生成してメモリにのみ保持する。終了コードはPASS=0、FAIL/PENDING=1。`--serve-review` の画面は各経路取得から最大15分で消去される。

手動レビュー追記後は、後述の再集計コマンドで入力を測定CSV、`--results-input` を `campaign03/results.jsonl`、`--benchmark-input` を `campaign03/benchmark.json`、`--review-file` を `campaign03/review.json` に置き換える。高速回避要件の不適合はレビュー完了後も残る。

## 1. 準備と保存方針

リポジトリルートから実行する。Python 3.12以降とプロジェクトの依存関係を用意する。

macOS / zsh:

```zsh
.venv/bin/python -m pip install -e 'data_collection[test]'
```

Windows / PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -e 'data_collection[test]'
```

Apple Developer AccountのMaps ID・秘密鍵・Key ID・Team IDから、`server_api` scopeの認証JWTと短期access tokenを発行する。[Appleのトークン作成手順](https://developer.apple.com/documentation/applemapsserverapi/creating-and-using-tokens-with-maps-server-api)を参照する。既存の安全な発行手順で、現在のセッションの `APPLE_MAPS_ACCESS_TOKEN` に設定する。tokenや秘密鍵をCSV、コマンド履歴、共有ログ、Gitへ保存しない。

測定JSONLには時間・距離・診断コード・出発日時・観測IDなどだけを保存する。生レスポンス、Authorizationヘッダー、座標入りURLは保存しない。経路形状は目視確認画面のメモリ上で取得後最大15分だけ保持する。

`data_collection/output/` はGit管理対象外。以降の `pilot01`、`formal01` は実行ごとに新しい名前に変える。既存出力があると、APIを呼ぶ前に終了コード2となる。明示的な置換には `--overwrite` が必要で、入力ファイルと同じ場所への出力は禁止する。

## 2. まず既存結果を診断する（API呼び出しなし）

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/config/apple_maps_poc_routes.csv \
  --results-input data_collection/output/apple_maps_poc_results.jsonl \
  --summary data_collection/output/initial-analysis-v2.json
```

PowerShell:

```powershell
.\.venv\Scripts\python.exe data_collection/scripts/apple_maps_poc.py `
  --cases data_collection/config/apple_maps_poc_routes.csv `
  --results-input data_collection/output/apple_maps_poc_results.jsonl `
  --summary data_collection/output/initial-analysis-v2.json
```

旧形式のJSONLも読めるが、旧実装で失われたHTTPステータス・欠落フィールドは復元できない。旧データだけで正式PASSにはならない。`by_prefecture`、`by_endpoint`、`error_counts`、`failed_route_ids`、`avoided_routes` を確認する。旧データのendpointは `unknown` となる。

新規測定では `http_error`、`timeout`、`transport_error`、`invalid_json`、`no_route`、`missing_field`、`invalid_type`、`unexpected_count` を区別する。`diagnostic` は欠落フィールド、配列件数、取得できたAPIエラーコードを含む。解析失敗時もHTTPステータスを保持し、応答未受信時だけ0になる。

## 3. 実在経路とアプリ比較時間を入力する

初期CSVは生成座標の雛形。手入力する場合は別名へコピーし、道路からアクセスできる実在の施設・駐車場に置き換える。自動準備を使用する場合は冒頭のv2入力とWeb比較収集の手順に従う。

| 列                                    | 入力内容                                                               |
| ------------------------------------ | ------------------------------------------------------------------ |
| `route_id`                           | 重複しない英数字・`_`・`-`・`.`のID                                            |
| `prefecture`                         | fukuoka / saga / nagasaki / kumamoto / oita / miyazaki / kagoshima |
| `scenario`                           | urban / mountain / coastal / highway_allowed / highway_avoided     |
| `origin_lat`, `origin_lng`           | 出発地点の緯度・経度                                                         |
| `destination_lat`, `destination_lng` | 目的地点の緯度・経度                                                         |
| `highway_allowed`                    | 高速可はtrue、不可はfalse。APIと回避集計はこの列に従う                                  |
| `apple_maps_seconds`                 | 同条件のApple Mapsアプリ表示時間。25分なら1500。正の整数                               |
| `departure_at`                       | 出発日時。例 `2026-10-01T09:00:00+09:00`                                 |
| `baseline_observed_at`               | アプリ表示を確認した日時。タイムゾーン必須                                              |
| `baseline_device`                    | 比較に使った端末・OSなど。例 `iPhone / iOS ...`                                 |
| `pair_id`                            | 往復2行で共通のID。それ以外の行は空欄                                               |

末尾4列は旧CSV互換のため任意列だが、正式評価では比較日時と端末を全行に記入し、各県最低1往復ペアを用意する。ペアは同じ県・高速条件で座標が反転したちょうど2行とする。往復の時間が同値でも不合格にはしない。

アプリを自動車・同じ出発日時・同じ高速条件に設定し、**比較値を先に入力してから測定用CSVを確定する**。測定後にCSVの比較値や日時を変更するとハッシュが変わるため、その結果とレビューは正式評価に再利用できない。新しい条件で再測定する。

`--departure-at` はCSV内の出発日時が空欄の行への共通値。各行の値が優先される。どちらも未指定なら呼び出し直前の時刻をAPIへ送信・記録するが、診断実行として扱う。APIへはUTCで送信する。

正式評価の入力条件は、各県20件以上、各県に全5シナリオ、各県最低1往復ペア、比較値・比較メタデータの全件入力。生成雛形と同じ座標のまま、または絞り込み実行では正式PASSにならない。

入力確認:

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/config/apple_maps_poc_routes.csv --dry-run
```

```powershell
.\.venv\Scripts\python.exe data_collection/scripts/apple_maps_poc.py --cases data_collection/config/apple_maps_poc_routes.csv --dry-run
```

`formal_ready`、`missing_baselines`、`missing_comparison_metadata`、`missing_scenarios`、`missing_pair_prefectures`、`generated_template` を確認する。`valid=true` は構文が正しいという意味で、実在経路を保証しない。

## 4. 少数ケースで試験する

以下は福岡県の指定ケースを抽出する例。実際のCSVにあるIDへ置き換える。

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/config/apple_maps_poc_routes.csv \
  --prefecture fukuoka --route-ids fukuoka-01,fukuoka-05 \
  --output data_collection/output/pilot01.jsonl \
  --summary data_collection/output/pilot01-summary.json \
  --review-template data_collection/output/pilot01-review.json \
  --serve-review
```

```powershell
.\.venv\Scripts\python.exe data_collection/scripts/apple_maps_poc.py `
  --cases data_collection/config/apple_maps_poc_routes.csv `
  --prefecture fukuoka --route-ids fukuoka-01,fukuoka-05 `
  --output data_collection/output/pilot01.jsonl `
  --summary data_collection/output/pilot01-summary.json `
  --review-template data_collection/output/pilot01-review.json `
  --serve-review
```

失敗ケースだけの再試験には `--failed-from data_collection/output/pilot01.jsonl` を使う。`--route-ids`、`--prefecture`、`--failed-from` はAND条件で、CSV順を保つ。不明ID、抽出0件は入力エラー。少数・失敗ケースだけの実行結果を、全件評価へ継ぎ足して成功率を水増ししない。

単独の経路診断には `--review-route fukuoka-05` を使い、別名の `--output` と `--summary` を指定する。このモードは高速可でもDirectionsを使用し、**新しい観測**として保存する。古い測定のレビューを承認するための代替観測にはならない。

## 5. 5候補の性能測定を設定する

例として `data_collection/config/apple_maps_poc_benchmark.json` を作る。以下のIDは説明用で、現在の生成雛形とは高速条件が異なる。正式CSV内の実際のIDに置き換える。

```json
{
  "groups": [
    {
      "group_id": "fukuoka-allowed",
      "route_ids": ["real-a1", "real-a2", "real-a3", "real-a4", "real-a5"],
      "highway_allowed": true,
      "stay_seconds": {"real-a1": 1800, "real-a2": 1800, "real-a3": 900, "real-a4": 900, "real-a5": 1200}
    },
    {
      "group_id": "fukuoka-avoided",
      "route_ids": ["real-b1", "real-b2", "real-b3", "real-b4", "real-b5"],
      "highway_allowed": false,
      "stay_seconds": {"real-b1": 1800, "real-b2": 1800, "real-b3": 900, "real-b4": 900, "real-b5": 1200}
    }
  ]
}
```

各グループは出発地・高速条件・出発日時を共有する5件で、目的地は異なる必要がある。滞在時間は全候補に0以上の秒数を明示する。設定チェックは `--benchmark-config ... --dry-run` で可能。

- 高速可: 往路5件をETA一括照会し、候補別の復路ETAと往路Directionsを取得する。正常時11呼び出し／試行。
- 高速不可: 候補別に往路・復路Directionsを取得し、往路の経路形状を再利用する。正常時10呼び出し／試行。
- 復路出発日時は往路出発日時＋往路所要時間＋候補別滞在時間。
- 最大5並列、キャッシュ・自動リトライなし。全体4秒を超える未完了処理はキャンセルする。
- 既定20試行／グループ。高速可・不可各1グループなら正常時合計420呼び出しが通常測定に加わる。`--benchmark-repeats` が20未満の場合は診断扱い。
- 全試行を分母とした完全成功率99%以上、各グループp95が4秒以内を要求する。未完了試行は完了時間を無限大相当として扱い、p95が未完了に当たる場合はJSONで `null` と `p95_includes_incomplete=true` を表示する。
- これはProviderの往復・往路経路取得の性能。DBや推薦スコア計算を含む推薦API全体の性能合格ではない。

## 6. 正式測定と経路の確認

少数試験の問題を解消し、実在経路・比較値を確定してから、絞り込みなしで実行する。

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/config/apple_maps_poc_routes.csv \
  --output data_collection/output/formal01.jsonl \
  --summary data_collection/output/formal01-summary.json \
  --review-template data_collection/output/formal01-review.json \
  --benchmark-config data_collection/config/apple_maps_poc_benchmark.json \
  --benchmark-output data_collection/output/formal01-benchmark.json \
  --serve-review
```

```powershell
.\.venv\Scripts\python.exe data_collection/scripts/apple_maps_poc.py `
  --cases data_collection/config/apple_maps_poc_routes.csv `
  --output data_collection/output/formal01.jsonl `
  --summary data_collection/output/formal01-summary.json `
  --review-template data_collection/output/formal01-review.json `
  --benchmark-config data_collection/config/apple_maps_poc_benchmark.json `
  --benchmark-output data_collection/output/formal01-benchmark.json `
  --serve-review
```

測定後にブラウザーで `127.0.0.1` の確認画面が開く。通常測定ではDirectionsを使ったケースの実際の応答を表示し、再取得しない。経路名、案内、経路線、距離、時間、`hasTolls`、出発日時、実行・観測IDを確認する。背景地図はなく、北が上、緑が出発、赤が到着。

`hasTolls=true` は有料道路を含むという意味で、有料一般道路か高速道路かを目視で切り分ける。`false` でも無料高速道路を使わないことの証明にはならない。Apple Mapsアプリの再検索経路がAPIと一致するかを確認し、アプリ表示だけでAPIの高速回避を合格にしない。

経路形状は**取得後**15分で破棄される。後続の測定が長い場合は画面を開く前に期限切れとなり得る。期限内に確認しきれなければ新しい実行の観測として取り直し、未確認の古い観測をPASSにしない。Ctrl-Cで画面サーバーを終了できる。スクリーンショットなどを保存する場合は、その保存条件も規約レビューで確認する。

`diagnostic.review_geometry_error=true` のケースは形状表示できていないため、表示がないことを高速回避成功と扱わない。

## 7. 手動レビューを記入し、APIなしで最終集計する

生成した `formal01-review.json` の実行ID、入力ハッシュ、結果ハッシュ、観測IDは変更しない。各項目に `status`（PASS / FAIL / PENDING）、`reviewer`、タイムゾーン付き `reviewed_at`、`evidence` を記入する。

- `highway`: 高速不可の全ケース。`uses_highway` をtrue/falseで記録する。trueならFAIL。有料道路フラグがtrueで高速を使っていない場合は `road_type_reason` に道路種別の根拠も記入する。
- `pairs`: 全往復ペア。各方向の取得結果と非対称性の確認内容を記録する。時間差0でも確認自体ができればPASSにできる。
- `policy`: `terms`、`privacy`、`attribution`、`quota`。現在の契約・送信内容・表示条件・利用枠と整合するかを確認し、参照URLや確認文書を証跡として記録する。

空欄、失敗した経路、別観測のID、入力・実行・結果ハッシュの不一致は手動PASSに反映されない。レビュー記録は測定後に追記するため、CSV自体は編集しない。

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/config/apple_maps_poc_routes.csv \
  --results-input data_collection/output/formal01.jsonl \
  --review-file data_collection/output/formal01-review.json \
  --benchmark-input data_collection/output/formal01-benchmark.json \
  --summary data_collection/output/formal01-final.json
```

```powershell
.\.venv\Scripts\python.exe data_collection/scripts/apple_maps_poc.py `
  --cases data_collection/config/apple_maps_poc_routes.csv `
  --results-input data_collection/output/formal01.jsonl `
  --review-file data_collection/output/formal01-review.json `
  --benchmark-input data_collection/output/formal01-benchmark.json `
  --summary data_collection/output/formal01-final.json
```

共通日時をCLIで指定した測定は、再集計時にも同じ `--departure-at` を指定する。再集計にはtoken不要。`--results-input` と新しいAPI測定・確認画面は同時に使えない。

## 8. 判定と終了

summaryの `schema_version=2`、`gate_details` の `status`・`reason`・`required` を読む。旧 `gates` は互換用の真偽値で、PENDINGもfalseになる。

- 成功率: 全入力が分母。140件なら139件以上成功。
- `baseline_complete`: 全入力に有効な比較秒数があるか。APIの失敗とは独立。
- 誤差: 比較可能な成功ケースから計算する。正式ゲートは全比較値入力と成功率99%以上が前提。`comparison_count` を併記する。
- `avoided_route_tolls_zero` と `single_call_latency_p95_under_4s` は診断項目（`required=false`）。正式判定には高速回避レビューと5候補の全体性能を使う。
- 必須項目がすべて合格ならPASS、明確な不合格が1つでもあればFAIL、それ以外はPENDING。部分試験でも成功率などが不足すればFAILになるが、正式なProvider採否には入力準備状況も合わせて判断する。

| 終了コード | 意味 |
|---|---|
| 0 | PASS、またはdry-run・雛形生成の正常終了 |
| 1 | PENDINGまたはFAIL。summaryに理由がある |
| 2 | 入力・設定・出力先の問題、token未設定 |

証跡と採否を [POC判定記録](../Handover/apple-maps-server-api-poc-v1.md) に追記する。スクリプトの実装・テスト完了だけでH-03やA-01を完了にしない。

終了時にtokenをセッションから削除する。

```zsh
unset APPLE_MAPS_ACCESS_TOKEN
```

```powershell
Remove-Item Env:APPLE_MAPS_ACCESS_TOKEN
```

## 9. 実装テスト

```zsh
.venv/bin/python -m pytest data_collection/tests -q
```

```powershell
.\.venv\Scripts\python.exe -m pytest data_collection/tests -q
```

API応答はMockTransportで模擬し、実APIやtokenは使わない。確認画面のテストはlocalhostへの一時的なバインドを必要とする。

## 参考資料

- [Apple Maps Server API](https://developer.apple.com/documentation/applemapsserverapi)
- [ETA endpoint](https://developer.apple.com/documentation/applemapsserverapi/-v1-etas)
- [Directions endpoint](https://developer.apple.com/documentation/applemapsserverapi/-v1-directions)
- [DirectionsResponse](https://developer.apple.com/documentation/applemapsserverapi/directionsresponse)
- [MVP基本設計書](../SystemDesign/mvp-basic-design-v1.md)
