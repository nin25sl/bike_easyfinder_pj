---
title: iOS UI改修の実装・ユーザー実行手順書作成タスク v1
published: 2026-10-02
updated: 2026-10-02
description: マッチングアプリ型UIの実装手順とユーザー実行手順を別文書に整理するSC作業記録
tags: [SC, tasks, ios, documentation]
category: tasks
draft: false
---

# iOS UI改修の実装・ユーザー実行手順書作成タスク v1

## 目次

<inline-toc preview="3"></inline-toc>

## 目的・影響整理

今回実装したSwiftUI画面を再現・保守できるよう実装手順を残し、ユーザーが実装知識なしで起動・操作確認できる文書を別に用意する。担当はSC。変更範囲は新規Markdownのみとし、アプリ、要件・基本設計、他部門の成果物は変更しない。

`.cursor/rules/basic-rule.mdc`、`procedure-documentation-publish.mdc`、`documentation-templates.mdc` を確認した。テンプレの参照先は本リポジトリでは `Template/` にあるため、`procedure_template.md`、`documentation_pitfalls.md`、`todo_daily_template.md` の実体を使用する。

## 今日のゴール

- [x] 実装・保守担当向けの実装手順をProcedureへ格納する。
- [x] ユーザー向けの起動・画面操作手順を別文書としてProcedureへ格納する。
- [x] コマンド、参照先、現実装との整合を確認する。

## タスク一覧

| タスク作成日 | タスク概要 | 完了予定日 | 備考 | ステータス |
|---|---|---|---|---|
| 2026-10-02 | 影響・変更概要とルール・テンプレの確認 | 2026-10-02 | 文書化のみ、担当SC | 完了 |
| 2026-10-02 | 実装手順書の作成 | 2026-10-02 | Procedure/ios-ui-refresh-implementation-procedure-v1.md | 完了 |
| 2026-10-02 | ユーザー実行手順書の作成 | 2026-10-02 | Procedure/ios-ui-refresh-user-execution-procedure-v1.md | 完了 |
| 2026-10-02 | 文書整合・リンク・コマンドの確認 | 2026-10-02 | 既存の検証結果を参照、アプリの再テストは行わない | 完了 |

## 格納・公開範囲

既存の手順書格納先 `docs/bike_easyfinder_pj/Procedure/` に2文書を作成する。今回の「フォルダに格納」はローカル文書作成として扱い、Procedure APIへの投稿とGitHub Pushは行わない。既存の実装結果を手順化する作業であり、新たな改修計画・テストエビデンス承認を起票するものではない。`approved` タグは付けない。

## 未完了事項の扱い

Tinderと同一フォントの導入、指定Mobbin画面の厳密な照合、本番画像・推薦API・ETA対応は未完了として両文書へ明記する。過去の自動テスト成功を、未実施の実機・全Dynamic Type・ダークモード試験の成功とは記載しない。

## 成果物と確認結果

- [実装手順書](../../Procedure/ios-ui-refresh-implementation-procedure-v1.md)：実装箇所、写真・書体対応、ビルド、自動テスト、キャプチャ取得、復旧手順を記載。
- [ユーザー実行手順書](../../Procedure/ios-ui-refresh-user-execution-procedure-v1.md)：Simulator起動、位置設定、条件選択、スワイプ・保存・詳細・終了手順を記載。
- SCタグを含むfrontmatter、テンプレの目次、Markdownのコードフェンス、相対リンクの実在、zshコードブロックの構文を確認し、すべて正常。
- 画面の操作名とテストの入力条件を現コードと照合した。`git diff --check` も正常。
- 文書中のテスト結果は2026-10-02の既存結果を参照した。今回の文書作成では、コマンドの実行やアプリの再テストは行っていない。
