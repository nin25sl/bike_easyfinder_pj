---
title: iOS マッチングアプリ型UI 実装手順書 v1
published: 2026-10-02
updated: 2026-10-02
description: SwiftUIの写真カード・スワイプ・保存一覧・共通デザインを実装し、ビルドと自動テストで確認する手順
tags: [SC, Procedure, ios, swiftui, implementation]
category: Procedure
draft: false
---

# iOS マッチングアプリ型UI 実装手順書 v1

## 目次

<inline-toc preview="3"></inline-toc>

## 目的

実装・保守担当者が、今回のマッチングアプリ型UIの構成と変更点を把握し、画像・書体の差し替えや画面修正後の検証を再現できるようにする。通常の起動・操作は [ユーザー実行手順書](ios-ui-refresh-user-execution-procedure-v1.md) を使用する。

## 背景

ユーザーが配置した `stitch_touring_spot_matcher_ui/` のUI案を参考に、既存のiOS固定データ版へ写真中心のカード、左右スワイプ、丸いリアクションボタン、ピンク〜コーラルの配色を反映した。

本書は実装済み内容の手順化であり、新規の設計承認書ではない。StitchのHTML、既存のCanvas、要件定義書を直接改修したものではない。担当部門はSC。

### 対象と未完了事項

| 項目 | 現状 |
|---|---|
| 対象アプリ | `ios/BikeEasyFinder/` のSwiftUIアプリ、iOS 17以上 |
| 推薦・所要時間 | 既存の固定Spot・固定値を使用。本番推薦API・本番ETAへの接続は対象外 |
| 保存 | 既存のSwiftDataによるリアクション・Spot保存とUserDefaultsによる前回条件を継続 |
| 写真 | Stitch案の2枚を同梱したイメージ素材。個別目的地の写真として検証したものではない |
| 書体 | 現在はiOS標準書体。Tinderと同一書体の導入は未完了 |
| 参照画面 | 指定Mobbin画面は取得できず、厳密な画面・書体一致は未確認 |
| 本番機能 | 天気、道路規制、推薦・分析・削除APIの実装は本書の対象外 |

## 事前準備物

- 本リポジトリの作業コピー、macOS、Xcode、XcodeGen。
- iOS 17以上のiPhone Simulatorランタイム。
- 検証実績：Xcode 26.3、iOS 26.3系のiPhone 17 Pro Simulator。
- Simulatorの位置情報を設定できること。実機向け署名は本書のSimulator手順には不要。
- 画像変更時は採用素材の出典と利用条件、書体変更時はアプリへの埋め込みが許可されたTTF/OTF。

以下のターミナル操作はzshを前提とする。作業フォルダが異なる場合は最初のパスを置き換える。

```zsh
cd /Users/yuya/bike_easyfinder_pj
xcodebuild -version
xcodegen --version
xcrun simctl list devices available
git status --short
```

XcodeまたはXcodeGenが見つからない場合は、セットアップを完了してから再開する。生成済みXcodeプロジェクトに手作業の設定がある場合は、再生成前に差分を確認し、必要な設定を `project.yml` に反映する。

## 手順

### 1. 変更対象を確認する

次のパスは `ios/BikeEasyFinder/` を基準とする。

| パス | 実装内容 |
|---|---|
| `BikeEasyFinder/Features/Shared/DesignComponents.swift` | `AppTheme`、`AppTypography`、`BrandHeading`、`SpotImages`、`SpotArtwork`、`SpotHero`、チップ・CTA |
| `BikeEasyFinder/App/BikeEasyFinderApp.swift` | 起動時の同梱フォント登録と本文書体の適用 |
| `BikeEasyFinder/Features/Recommendation/RecommendationCardView.swift` | スワイプ、4操作ボタン、候補件数、保存導線、Undo |
| `BikeEasyFinder/Features/Home/HomeView.swift` | 写真カード、検索CTA、前回条件・保存一覧への導線 |
| `BikeEasyFinder/Features/Conditions/ConditionsView.swift` | 時間・興味・道路条件のピル型選択 |
| `BikeEasyFinder/Features/Interested/InterestedSpotsView.swift` | 写真グリッド、保存解除メニュー、大きな文字での1列表示 |
| `BikeEasyFinder/Features/Spot/SpotDetailView.swift` | 共通写真・書体・ナビCTA |
| `BikeEasyFinder/Features/Onboarding/`、`Settings/`、`Navigation/` | 共通書体の適用。画面遷移・既存機能を継続 |
| `BikeEasyFinder/Resources/Images/` | `TouringCoast.png`、`TouringRoad.jpg`、素材の説明 |
| `BikeEasyFinder/Resources/Fonts/README.md` | フォント導入条件とPostScript名の確認手順 |
| `BikeEasyFinderTests/SpotImagesTests.swift` | 同梱写真2枚をデコードできることの検証 |
| `BikeEasyFinderUITests/DiscoveryFlowTests.swift` | 条件設定から左右スワイプ、Undo、保存、詳細までの操作テスト |
| `project.yml` | iOSターゲット、テストターゲット、Markdownのビルド除外 |

### 2. 共通配色と文字スタイルを適用する

1. `AppTheme` のブランド色、コーラル色、淡色背景、グラデーションを参照する。
2. 画面の文字には `AppTypography.font` を使い、本文・見出し・キャプションと太さを指定する。
3. 選択肢は `ChoiceChip`、主要操作は `PrimaryBottomAction` に統一する。
4. 背景・本文色はシステム色を使い、ブランド淡色背景はライト／ダークで切り替える。
5. Dynamic Type、VoiceOver用ラベル、Reduce Motionの分岐を維持する。

`AppTypography` はProxima Novaの既知のPostScript名を暫定的に検索し、使用できなければiOS標準書体へ戻す。フォントファイルなしで「同一フォント化済み」と扱わない。ナビゲーションなどのシステム部品にはシステム書体が残る。

### 3. 写真を同梱してカードに表示する

1. `Resources/Images/` にある2枚の画像を通常のバンドルリソースとして保持する。
2. `SpotImages` で `Bundle.main.url` と `UIImage(contentsOfFile:)` を使って読み込む。
3. `SpotArtwork` で `Image(uiImage:)`、元の色、領域に合わせた拡大・切り抜きを適用する。
4. 海タグ付き候補は `TouringCoast.png`、それ以外は `TouringRoad.jpg` を選ぶ。
5. `SpotHero` で下部の暗いグラデーション、名称、概要、タグ、概算距離を重ねる。
6. カード・保存一覧の「イメージ写真」表示を維持する。

検証中に画像が空白になる問題があったため、最終実装は名前によるSwiftUI画像検索ではなく明示的なファイル読み込みを採用した。画像が読めない場合は代替の背景・山アイコンを表示する。正式な個別Spot写真の導入は別作業とし、画像名だけで地点との一致を推測しない。

### 4. スワイプとリアクションを接続する

1. `RecommendationCardView` の現在のSpotと候補インデックスを使って1件ずつ表示する。
2. 横方向の移動が縦方向の1.5倍より大きい場合にカードを追従させ、終了時の横移動が100ptを超えたときだけ判定する。
3. 右スワイプを `.interested`、左スワイプを `.notInterested` に接続する。
4. ボタンの「今回は違う」「訪問済み」「興味あり」も同じ記録処理を通す。「詳細」は詳細画面を開き、候補を消費しない。
5. 直前のSpot・リアクション・インデックスを保持し、5秒間のUndoで元に戻す。
6. 大きな文字では操作を縦配置し、Reduce Motion有効時は回転・追従アニメーションを抑える。

モデル・保存形式・推薦ロジックをUI変更と同時に置き換えない。左右スワイプと上下スクロールの操作競合は、8節の自動テストと手動確認で確認する。

### 5. ホーム・条件設定・保存一覧・詳細を揃える

1. ホームに写真カードと、初回／前回条件に応じた検索CTAを配置する。
2. 条件設定で既存の `SearchCriteria` の時間・興味・高速道路可否を維持する。
3. 興味あり一覧を通常2列、大きな文字設定では1列のグリッドにする。
4. 「保存済み」メニューから解除できるようにする。
5. 詳細の所要時間・地図・情報の根拠・ナビ前確認への導線を維持する。

### 6. フォントを追加する場合の作業（未実施）

1. 対象画面の書体を特定し、アプリ埋め込みの利用許諾を確認する。
2. Regular・Semibold・BoldのTTF/OTFを `Resources/Fonts/` に配置する。
3. 実際のPostScript名を `AppTypography.font` の対応表へ設定する。Regolaなど別書体を採用する場合も、この対応表を更新する。
4. `AppTypography.registerBundledFonts()` による起動時登録と、各ウェイトの読み込みを確認する。
5. 英数字、日本語へのフォールバック、大きな文字での表示を確認する。

書体ファイルをTinderの配信サイトからコピーして代用する手順ではない。詳細は [フォント導入説明](../../../ios/BikeEasyFinder/BikeEasyFinder/Resources/Fonts/README.md) を参照する。

### 7. プロジェクトを生成し、テスト用にビルドする

リポジトリルートで実行する。SimulatorのUUIDは最初の一覧からコピーする。

```zsh
xcodegen generate --spec ios/BikeEasyFinder/project.yml
xcrun simctl list devices available
BIKE_SIMULATOR_UDID="使用するiPhoneのUUIDへ置換"
```

選択したSimulatorが `Shutdown` の場合だけ起動する。すでに `Booted` なら `boot` は不要。

```zsh
xcrun simctl boot "$BIKE_SIMULATOR_UDID"
xcrun simctl bootstatus "$BIKE_SIMULATOR_UDID" -b
```

続いてビルドする。

```zsh
xcodebuild \
  -project ios/BikeEasyFinder/BikeEasyFinder.xcodeproj \
  -scheme BikeEasyFinder \
  -destination "platform=iOS Simulator,id=$BIKE_SIMULATOR_UDID" \
  -derivedDataPath .build/ui-refresh \
  CODE_SIGNING_ALLOWED=NO build-for-testing
```

`TEST BUILD SUCCEEDED` を確認する。`project.yml` はアプリのソース配下の `**/*.md` を除外する。これによりFontsとImagesの同名READMEがアプリへ重複コピーされることを防ぐ。

### 8. 位置情報を準備し、自動テストを実行する

自動テストはSimulatorのアプリへ保存操作を行うため、動作確認専用のSimulatorを使用する。実機の利用データでは実行しない。

```zsh
xcrun simctl install "$BIKE_SIMULATOR_UDID" \
  .build/ui-refresh/Build/Products/Debug-iphonesimulator/BikeEasyFinder.app
xcrun simctl privacy "$BIKE_SIMULATOR_UDID" grant location com.bikeeasyfinder.app
xcrun simctl location "$BIKE_SIMULATOR_UDID" start --speed=1 --interval=1 \
  33.5902,130.4017 33.6002,130.4017
BIKE_UI_RESULT=".build/ui-refresh-$(date +%Y%m%d-%H%M%S).xcresult"
xcodebuild \
  -project ios/BikeEasyFinder/BikeEasyFinder.xcodeproj \
  -scheme BikeEasyFinder \
  -destination "platform=iOS Simulator,id=$BIKE_SIMULATOR_UDID" \
  -derivedDataPath .build/ui-refresh \
  -resultBundlePath "$BIKE_UI_RESULT" \
  -parallel-testing-enabled NO \
  CODE_SIGNING_ALLOWED=NO test-without-building
```

`TEST SUCCEEDED` と失敗0件を確認する。ビルド後にコードを編集した場合は、7節から再実行する。位置シミュレーションは2地点間の移動が終わるまで有効であり、長時間経過後に再テストする場合は再設定する。

- 単体テスト：保存・推薦・ViewModel・時間計算・画像デコード。
- UIテスト：「3時間」「おまかせ」で3候補を取得し、左右スワイプ、Undo、訪問済み、保存一覧、詳細を確認。
- テストの件数表示の検索は、見た目の `1 / 3` ではなく、VoiceOverラベルの `3件中1件目` を使用する。

### 9. キャプチャを確認して終了する

同じターミナルで実行する。

```zsh
BIKE_UI_ATTACHMENTS="${BIKE_UI_RESULT%.xcresult}-attachments"
xcrun xcresulttool export attachments \
  --path "$BIKE_UI_RESULT" \
  --output-path "$BIKE_UI_ATTACHMENTS"
xcrun simctl location "$BIKE_SIMULATOR_UDID" clear
```

エクスポート先の `manifest.json` を参照し、`conditions`、`discovery`、`saved`、`detail` のPNGを開く。ファイル名はUUIDになるため、manifestの `suggestedHumanReadableName` と対応付ける。写真・文字・操作領域を目視確認する。アプリの写真はオフライン表示できるが、MapKitの地図にはネットワークが必要な場合がある。

テスト失敗時も位置シミュレーションを解除する。XcodeGen再生成前の設定復元が必要な場合は、作業前の差分と比較し、自分の変更だけを戻す。未コミットの他作業を含む一括リセットは行わない。

## トラブルシューティング

| 症状 | 確認・復旧 |
|---|---|
| 写真が空白／代替アイコンになる | バンドル内のファイル名・拡張子、`SpotImages`、画像デコードテストを確認する |
| `Multiple commands produce ... README.md` | `project.yml` の `**/*.md` 除外を確認し、再生成する |
| 現在地取得失敗でUIテストが進まない | 対象UUID、位置権限、継続的な位置入力を再設定する |
| `CoreSimulatorService` へ接続できない | Xcode・Simulatorの起動、ランタイムの導入、実行環境のアクセス権を確認する |
| 結果バンドルが作成できない | 既存ファイルを上書きせず、`BIKE_UI_RESULT` を新しい時刻で設定する |
| テスト成功でも写真が見えない | 操作テストだけでは見た目を保証しない。PNGを目視確認する |
| 書体が変わらない | TTF/OTFの同梱とPostScript名を確認する。現状のファイル未導入時は標準書体が正常 |

## 達成条件

- ビルドが成功し、全自動テストが失敗0件で完了する。
- カードと保存一覧で写真が表示され、画面キャプチャを確認できる。
- スワイプ・丸いボタン・Undo・保存・詳細が既存の状態管理へ接続されている。
- 同一フォント未導入、イメージ写真、固定データという制限を記録している。

### 既存の検証結果

2026-10-02の再検証では、ユニットテスト21件とUIテスト1件、計22件が成功した。結果はローカルの `.build/ui-refresh-recheck-20261002.xcresult`、画面は [UI改修確認資料](../MVP/ui-refresh-20261001/README.md) にある。`.build/` はGit管理外のため、別環境では本書の手順で再取得する。

実機、全Dynamic Typeサイズ、ダークモード、VoiceOverによる一連の操作、Apple Mapsへの引き渡しは、この22件の自動テストによる合格範囲には含まれない。本書作成時にアプリテストを追加実行したものではない。

## 参考書類

- [ユーザー実行手順書](ios-ui-refresh-user-execution-procedure-v1.md)
- [iOSアプリREADME](../../../ios/BikeEasyFinder/README.md)
- [写真素材の説明](../../../ios/BikeEasyFinder/BikeEasyFinder/Resources/Images/README.md)
- [作業記録](../SystemDesign/tasks/sc-ios-ui-refresh-documentation-v1-task.md)
- [手順書テンプレート](../../../Template/procedure_template.md)
