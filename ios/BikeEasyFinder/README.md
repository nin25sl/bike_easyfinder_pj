# BikeEasyFinder iOS MVP

iOS 17以上のSwiftUIアプリです。既存MVPデザイン案のS01〜S08を実装し、固定データではなく`/v1/recommendations`へ接続します。

実装済み:

- 初回説明、ホーム、条件入力、最大5件のカード、詳細、保存一覧、安全確認、設定。
- When In Use位置取得。検索終了後に位置情報を破棄。
- API timeout 5秒。ネットワーク、429、503、504だけ1回再試行。
- WeatherKitによる目的地天候の注意表示。取得失敗時も推薦を継続。
- Apple Mapsへの目的地引き渡しと座標copy fallback。
- SwiftDataによるリアクション保存。
- 明示同意後だけ匿名イベントを送信。installation IDと削除tokenはKeychain保存、queueは7日、batchは50件。
- 匿名データ削除API連携。

Macでの起動:

1. Xcode 15以降とXcodeGenを用意する。
2. このディレクトリで`xcodegen generate`を実行する。
3. `BikeEasyFinder.xcodeproj`を開き、Signing TeamとWeatherKit capabilityを確認する。
4. local APIを起動し、Simulatorなら`BIKE_API_BASE_URL=http://127.0.0.1:8000`を使用する。
5. 実機では`127.0.0.1`をMacのLAN IPへ変更する。限定βではHTTPS staging URLを使用する。

Apple Maps 140経路POC、WeatherKit実機、TestFlight E2Eはrelease gateであり、Mac、署名、短期access token、staging環境で実施します。

位置情報をSimulatorで確認する場合は、XcodeのLocationメニューから任意の位置を設定してください。

## マッチングアプリ型UI（2026-10-01）

Stitch案（`stitch_touring_spot_matcher_ui`）の写真中心の構成を、白基調・ピンク〜コーラルのアクセントでSwiftUIへ反映しています。ダークモードではシステムの背景・文字色へ追従します。

- ホーム：写真カードと検索CTA。
- 条件設定：時間・興味・道路条件のピル型選択。
- 提案：写真カード、右スワイプで興味あり、左スワイプでパス。丸いボタンで同じ操作、訪問済み記録、詳細表示。5秒間のUndoを維持。
- 興味あり：写真グリッド。保存済みメニューから解除可能。大きな文字サイズでは1列。
- 詳細：同じ写真・タイポグラフィ・CTAに統一。

写真はStitch案由来のイメージ素材であり、実際の各目的地の写真ではありません。

**同一フォントの導入は未完了です。** Tinder公式WebにはProximaNovaとRegolaの指定があり、参照Mobbin画面の書体は未確認です。現状はiOS標準フォントで表示し、Proxima Novaを暫定的な差し替え先として共通化しています。利用許諾済みTTF/OTFを用意した後の組み込み手順は [Fonts/README.md](BikeEasyFinder/Resources/Fonts/README.md) を参照してください。

UIの操作回帰テストは `BikeEasyFinderUITests/DiscoveryFlowTests.swift`。Simulatorの位置情報を福岡付近へ設定し、アプリへの位置情報アクセスを許可した状態で実行します。条件設定、左右スワイプ、訪問済み記録、Undo、ボタンからの保存、保存一覧、詳細表示を確認し、画面キャプチャをxcresultへ保存します。

位置情報が単発入力後に取得できなくなるSimulatorでは、テスト前に `xcrun simctl location booted start --speed=1 --interval=1 33.5902,130.4017 33.6002,130.4017` を実行してください。テスト後は `xcrun simctl location booted clear` で解除します。
