# Apple Maps PoC 再実施結果（2026-09-30）

最終判定: **FAIL**。Server APIは `Tolls` のみ対応し、無料高速を含む高速道路回避を指定できない。人のレビューだけで解消する未完了状態ではなく、必須要件への不適合である。

## 自動実施の完了範囲

1. 国土地理院を出典とする実在地点から7県各20件、140件・70往復ペアを準備。佐賀の同名県外郵便局をv2で修正し、自治体コードを検証。
2. 利用者承認済みのApple Maps Web比較時間を140件取得。入力条件が一致する既存53件を保持し、残り87件を再取得。ネイティブアプリとの同等性は未確認。
3. 長距離28ケースの対照確認と、140件の個別API測定を実施。
4. 5候補の往復時間・往路経路について14グループ各20回、計280試行を実施。手動レビューは自動承認せず、未記入JSONを作成。

## 条件・証跡

- 実行ID: `c790637f-93a1-4411-8947-213f2c7ea06f`
- 入力ハッシュ: `5b10d9123ee8af03173a3d7e83d405c9c794d66ddfea04a24246295fc8bc05a4`
- 結果ハッシュ: `74a9b521644364d555aefa6536f62df31d560bdf5261b80f2f77b8a22722d3cd`
- 出発日時: 2026-10-01 10:00 JST（01:00 UTC）。滞在時間は候補ごとに1800秒。
- Web観測日時（UTC）: 2026-09-29T23:02:56.641304Z ～ 2026-09-30T12:41:12.091264Z。同時刻に観測した比較ではなく、予測更新の影響を含み得る。
- Web表示は分単位。Server APIと同じ座標・出発日時を指定したが、高速不可ではWebの高速道路回避とAPIの有料道路回避に条件差がある。
- 実行環境はローカルMacのネットワーク。DB・推薦処理を含む推薦API全体の性能評価ではない。
- [測定CSV](../../../data_collection/output/poc-auto/formal-with-web-baselines-v2.csv) / [Web観測証跡](../../../data_collection/output/poc-auto/web-baselines-complete-v2.jsonl)
- [集計JSON](../../../data_collection/output/poc-auto/campaign-v2/summary.json) / [測定JSONL](../../../data_collection/output/poc-auto/campaign-v2/results.jsonl) / [性能試行](../../../data_collection/output/poc-auto/campaign-v2/benchmark.json)

## 個別測定

- API取得成功: 140/140（100.00%）。単一呼び出しp95: 642.79 ms。
- 失敗ID: なし。
- 高速可70件の比較: 中央値誤差 0.65%、p95誤差 7.78%。
- 高速不可70件の比較（条件差あり・診断のみ）: 中央値誤差 0.52%、p95誤差 5.76%。
- 高速不可でhasTolls=true: 0件、不明: 0件。hasTolls=falseでも無料高速の不使用は証明しない。

## 5候補の性能

| グループ | 完全成功 | p95(ms) | 4秒超過 | 呼出数 |
| --- | ---: | ---: | ---: | ---: |
| fukuoka-allowed | 20/20 | 1351.0 | 0 | 220 |
| fukuoka-avoided | 20/20 | 1298.46 | 0 | 200 |
| saga-allowed | 20/20 | 1180.3 | 0 | 220 |
| saga-avoided | 20/20 | 1036.37 | 0 | 200 |
| nagasaki-allowed | 20/20 | 1037.9 | 0 | 220 |
| nagasaki-avoided | 20/20 | 949.66 | 0 | 200 |
| kumamoto-allowed | 20/20 | 1174.12 | 0 | 220 |
| kumamoto-avoided | 20/20 | 1729.45 | 0 | 200 |
| oita-allowed | 20/20 | 1107.49 | 0 | 220 |
| oita-avoided | 20/20 | 956.98 | 0 | 200 |
| miyazaki-allowed | 20/20 | 1244.97 | 0 | 220 |
| miyazaki-avoided | 20/20 | 979.09 | 0 | 200 |
| kagoshima-allowed | 20/20 | 1360.98 | 0 | 220 |
| kagoshima-avoided | 20/20 | 1043.14 | 0 | 200 |

性能ゲート: **PASS**。全試行を分母とし、未完了処理を除外しない。キャッシュ・自動リトライなし、最大5並列、1試行全体4秒期限。

## 人によるレビューと次の判断

- [review.json](../../../data_collection/output/poc-auto/campaign-v2/review.json) は高速不可70件・往復70ペア・規約等4項目をすべてPENDINGとして作成。確認者・確認日時・証跡・判定は人が記入する。
- [施設名付き確認一覧](../../../data_collection/output/poc-auto/campaign-v2/review-worklist.csv) と [地点の出典](../../../data_collection/config/apple_maps_poc_routes_formal_v2.metadata.json) を参照。確認一覧の編集だけでは判定へ反映されず、記録先はreview.json。
- Web版で目的地まで徒歩が必要という警告: 12件（fukuoka-04, fukuoka-07, fukuoka-08, fukuoka-11, fukuoka-12, fukuoka-13, fukuoka-16, fukuoka-14, fukuoka-20, fukuoka-03, fukuoka-15, fukuoka-19）。建物代表座標の車両アクセスを要確認。
- ローカル画面の経路形状は取得から最大15分で消去する。期限切れ後の再取得は別観測となり、古い測定を確認済みにはできない。
- 道案内中の「高速道路方面」という文字列だけでは、その高速道路を利用した証拠にならない。道路種別は経路線と案内を確認する。
- 高速道路回避要件を維持する場合は [ADR-002の代替Provider比較案](adr-002-routing-provider-highway-avoidance.md) をレビューする。要件・契約・Providerの変更は未承認。
- 検証: データ収集側の全テスト72件成功、diffの空白チェック成功。

## APIを呼ばない再集計

```zsh
.venv/bin/python data_collection/scripts/apple_maps_poc.py \
  --cases data_collection/output/poc-auto/formal-with-web-baselines-v2.csv \
  --results-input data_collection/output/poc-auto/campaign-v2/results.jsonl \
  --benchmark-input data_collection/output/poc-auto/campaign-v2/benchmark.json \
  --review-file data_collection/output/poc-auto/campaign-v2/review.json \
  --summary data_collection/output/poc-auto/campaign-v2/reviewed-summary.json
```

PowerShellではPythonを `.\.venv\Scripts\python.exe`、行継続をバッククォートに置換する。再集計には資格情報不要。
