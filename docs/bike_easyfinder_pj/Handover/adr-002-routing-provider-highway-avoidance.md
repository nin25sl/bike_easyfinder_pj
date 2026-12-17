# ADR-002: 高速道路回避を満たすRouting Providerの再選定

日付: 2026-09-30 / 状態: 提案・人による選択待ち

## 問題

MVPでは高速道路を使用しない条件で候補の往復所要時間と経路を取得する。Apple Maps Server APIの [DirectionsAvoid](https://developer.apple.com/documentation/applemapsserverapi/directionsavoid) は `Tolls` のみ対応し、無料高速を含む高速道路回避を指定できない。以前のPoCにあった `Highways` は公式な対応値ではなかった。`Tolls` も合理的な代替がなければ有料道路を返し得る。

単に高速道路のない経路で成功したこと、または `hasTolls=false` をもって要件適合とはしない。既存Apple PoCの比較値・性能は診断資料として残し、必須ゲートのFAILを手動レビューで上書きしない。

## 比較候補

| 候補 | 公式仕様で確認できた指定 | 次の検証 |
| --- | --- | --- |
| Apple Maps Server API継続 | `avoid=Tolls` のみ | 現行の高速道路回避要件に不適合。採用するなら要件変更の承認が必要 |
| Google Routes API | `routeModifiers.avoidHighways=true`。合理的な範囲で高速道路を避ける優先指定 | 九州140件、回避できない場合の扱い、5候補性能、Apple地図上での表示条件、費用・Privacyを確認 |
| Mapbox Directions API | `exclude=motorway`。回避違反の情報も仕様に存在する | 日本の道路分類との対応、回避違反時の拒否、同じ140件・性能・表示条件・費用を確認 |

出典: [Google RouteModifiers](https://developers.google.com/maps/documentation/routes/reference/rest/v2/RouteModifiers)、[Mapbox Directions API](https://docs.mapbox.com/api/navigation/directions/)。どちらも今回の実API測定・契約確認・採用承認は未実施。仕様上の指定値の存在だけでは高速不使用や4秒以内の性能を保証しない。

## 提案

高速道路回避を維持する場合は、代替Providerを同一の実在経路で比較する。選定時に、回避できない応答を正常な一般道経路として採用しない条件も定める。既存の比較元は利用者承認済みのApple Maps Webであり、ネイティブアプリとの同等性は確認済みとしない。

料金・利用条件・地図表示の制約は選んだ候補の現行契約で人が確認し、新規契約・課金・Provider切替を承認する。本ADRは選択肢の提示であり、要件変更やProvider変更を確定しない。
