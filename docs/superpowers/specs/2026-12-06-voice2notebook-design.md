# Voice2Notebook 設計書

日付: 2026-12-06

## 目的（なぜ作るか）

オープンスペースで数人が話す会話（1回最大2時間）を iPhone で録音し、その音声を手間なく Gemini Notebook（旧 NotebookLM）のノートブックにソースとして追加したい。

Gemini Notebook アプリ内蔵の録音機能は「1回1時間まで・文字起こしのみ保存」のため、2時間の会話には使えない。そこで「録音は別アプリ → ショートカット1回で指定ノートブックへアップロード」の流れを作る。

## ゴール / 非ゴール / アンチゴール

**ゴール**
- 録音アプリの共有メニューからショートカットを1回起動し、ノートブックを選ぶだけで音声がソースとして追加される。
- 最大2時間の録音を扱える。
- 初期設定（PC 側）は1回きり。以降は iPhone だけで完結する。

**非ゴール**
- ノートブックの新規作成、ソースの削除・編集。
- 文字起こし完了までの待機・結果表示（Gemini Notebook アプリで確認する）。
- 他人への配布、複数アカウント対応。

**アンチゴール（動いても失敗とみなすもの）**
- 秘密情報（client_secret / refresh_token）がショートカット本体に埋め込まれ、ショートカット共有で漏れる構成。
- 7日ごとにトークンが切れて再設定が必要になる構成。
- 2時間の録音が上限超過で送れない構成。

## 制約・前提（調査結果）

- **録音アプリ**: iPhone 標準「ボイスメモ」を推奨（「録音を強調」で雑音・反響を低減、長時間録音可、共有メニューから m4a を渡せる）。Voice Record Pro にこだわりはない。共有メニューで音声ファイルを渡せるアプリなら同じショートカットで動く。
- **Gemini Notebook API**（Early Access Public Preview）: https://developers.google.com/notebook/docs
  - 個人 Google アカウントのみ対応（Workspace は 403）。notebook.google.com に一度ログイン済みであること。
  - API キー不可。OAuth 2.0 Bearer トークン必須。スコープ `https://www.googleapis.com/auth/notebook`。
  - GCP プロジェクトで `notebook.googleapis.com` を有効化。リクエストに `x-goog-user-project: <PROJECT_ID>` ヘッダーを付ける。
  - ノートブック一覧: `GET https://notebook.googleapis.com/v1/notebooks?pageSize=100`（`name`=`notebooks/{id}`, `displayName`）。
  - アップロード: `POST https://notebook.googleapis.com/upload/v1/notebooks/{id}/sources:upload?uploadType=media&source.displayName=<URLエンコード名>`、`Content-Type: audio/*`、本文はファイルのバイト列。
  - 上限: 200 MiB / 500,000語 / 20アップロード/分。処理は非同期（`state: PROCESSING` → `ACTIVE`/`FAILED`）。
  - Google ドライブのファイルIDや URL はソースにできない（アップロードのみ）。
- **未確認事項（最初に検証する）**: m4a（`audio/mp4` か `audio/x-m4a`）が受け付けられるか、2時間の音声が処理できるか。公式に明記なし。
- **ファイルサイズ見積り**: ボイスメモ標準（圧縮）で2時間 ≈ 60MB 前後。「ロスレス」設定だと200MBを超える可能性 → 圧縮設定を前提とする。
- **ショートカットの作成方法**: `.shortcut` ファイルは署名が必要で Windows から生成できない。成果物は「iPhone のショートカットアプリで組み立てる手順書」とする。
- **OAuth 同意画面**: 「テスト」状態だと refresh_token が7日で失効する。「本番」に公開（未検証アプリのまま・自分だけが利用）して失効を避ける。未検証アプリの警告画面はログイン時に1回出るだけで許容する。
- 開発環境は Windows PC（git 未初期化）。

## 検討した方式（Approaches）

| 方式 | 内容 | トレードオフ |
|---|---|---|
| **A. ショートカットから直接 API（採用）** | ショートカットが refresh_token でアクセストークンを取得し、API に直接アップロード | サーバー不要・200MBまで送れる。初回に PC で GCP/OAuth 設定が必要。秘密情報を iPhone に置く |
| B. Google Apps Script 中継 | ショートカット → GAS Web アプリ → API | トークン管理が楽。ただし GAS のペイロード上限約50MBで2時間録音が溢れる恐れ → 不採用 |
| C. ドライブ保存＋手動追加 | ショートカットはドライブ保存まで | 簡単だが「手間を減らす」効果が小さい → 不採用 |

ユーザーが A を選択。

## 設計

### 成果物

1. **PC 用セットアップスクリプト**（Python、`tools/` 配下）
   - `auth`: `client_secret.json` を使ってブラウザで OAuth 認可（ローカルループバック）→ `refresh_token` を取得し、`voice2notebook-config.json` を出力。
   - `list`: ノートブック一覧を表示（疎通確認）。
   - `upload <file> --notebook <id> [--mime ...]`: 指定ファイルをアップロードし、`ACTIVE`/`FAILED` になるまでポーリングして結果表示（m4a・2時間の検証用）。
2. **セットアップ手順書**（`docs/setup.md`）: GCP プロジェクト作成、API 有効化、同意画面（外部・本番公開）、デスクトップ用 OAuth クライアント作成、スクリプト実行、設定ファイルを iPhone に置く方法。
3. **ショートカット組み立て手順書**（`docs/shortcut.md`）: アクション1つずつの手順（スクリーンショットなしの文章で可）。

### 設定ファイル `voice2notebook-config.json`

```json
{
  "client_id": "...",
  "client_secret": "...",
  "refresh_token": "...",
  "project_id": "..."
}
```

iPhone の iCloud Drive `/Shortcuts/voice2notebook-config.json` に置き、ショートカットは実行時にここから読む（ショートカット本体に秘密情報を書かない）。

### ショートカット「ノートブックに送る」の流れ

1. 入力: 共有シートから受け取る音声ファイル（種類: ファイル/メディア）。入力がなければ「ファイルを選択」で選ばせる。
2. 設定ファイルを読み込み、JSON を辞書として取得。
3. `POST https://oauth2.googleapis.com/token`（form: `grant_type=refresh_token`, `client_id`, `client_secret`, `refresh_token`）→ `access_token`。失敗時は「再認証が必要」と通知して終了。
4. ノートブック一覧を取得 → `displayName` をリストから選択。
5. ソース名を入力（初期値: `yyyy-MM-dd HH:mm <元ファイル名（拡張子なし）>`）。
6. アップロード API に POST（本文=ファイル、`Content-Type` は検証で通った MIME、ヘッダー `Authorization` と `x-goog-user-project`）。
7. レスポンスに `source.name` があれば「アップロード完了（文字起こし処理中）: <ノートブック名>」と通知。エラーなら HTTP 本文の `error.message` を表示。

### エラー時の扱い

- トークン取得失敗 → 「PC で auth を再実行」と案内。
- 400（形式非対応）/ 413・上限超過 → メッセージをそのまま表示。
- 通信断 → 失敗を通知。自動リトライはしない（録音はボイスメモ側に残っている）。

## 実装順序（推奨）

1. GCP 設定 + `auth` + `list` で疎通確認。
2. **検証スパイク**: 実際の2時間 m4a を `upload` で送り、MIME と処理可否を確定。
   - m4a 自体が拒否される、または2時間で `FAILED` になる場合 → **分割して送る**（ユーザー決定）。1録音を約1時間ずつに分け、`<ソース名> (1/2)`, `(2/2)` のように複数ソースとして追加する。一部失敗時は成功/失敗したパートを通知に明示する。
   - 分割の実現手段（ショートカットのメディア操作でできるか、PC スクリプトでの事前検証など）は実装者が調べて決める。分割でも解決しない場合は止めてユーザーに報告する。
3. ショートカット手順書を作成し、iPhone で組み立て・実機テスト。

### 作業分担（Claude の判断）

- Claude（PC 上）: Python スクリプト、セットアップ手順書、ショートカット手順書の作成。
- ユーザー: GCP/OAuth 設定とブラウザでの認可、実録音での検証スパイク実行、iPhone でのショートカット組み立て・実機テスト。
- 計画はユーザー作業の箇所で一旦止まり、結果（受け付けられた MIME など）を受け取ってから続行する。ショートカット手順書の最終版は検証スパイクの結果確定後に仕上げる。

## 検証結果（2026-12-06）

- ボイスメモの約2時間録音（m4a、52.8 MiB）を `Content-Type: audio/mp4` でアップロード → `state: ACTIVE`。
- MIME は `audio/mp4` で確定。分割送信は不要。

## 決定事項（ユーザーが決めたもの）

- 方式 A（ショートカットから直接 API）。
- Gemini Notebook を使用。録音アプリは変更可（会話録音に最適なものを選ぶ）。
- 1回最大2時間、数人の会話。
- 2時間がそのまま通らない場合は、分割して複数ソースとして送ることを許容。
- 利用アカウントは個人 Google アカウント（@gmail.com）。

## Claude の判断（ユーザー未確認・修正可）

- 録音アプリはボイスメモ（圧縮設定）を推奨。
- ノートブックは毎回一覧から選択。
- ソース名は送信時に入力（初期値: 日時＋録音名）。
- アップロード受付で通知して終了（処理完了は待たない）。
- 秘密情報は iCloud Drive の設定ファイルに分離。
- PC スクリプトは Python。

## 実装者に任せる部分

- Python スクリプトの内部構成、使用ライブラリ（`google-auth-oauthlib` 等）。
- ショートカット手順書の書き方・粒度。
- 設定ファイルを iPhone に移す具体的手段の推奨（Windows 版 iCloud / メール添付 / AirDrop 等）。

## 追補（2026-12-27）: Scriptable 版

iOS ショートカットは Apple の署名がないと読み込めず、Windows から配布できない。手作業での組み立ても負担が大きいため、**Scriptable アプリ用スクリプト**（`scriptable/Voice2Notebook.js`）を iPhone 側の主手段にする（ユーザー決定）。ショートカット手順書は代替として残す。

- 起動: ボイスメモの共有メニュー → Scriptable → Voice2Notebook。スクリプト設定で共有シート入力「File URLs」、**「Always run in app」をオン**（共有拡張はメモリが少なく、約60MBの録音で落ちる恐れがあるため）。アプリから直接実行した場合はファイル選択画面を出す。
- 設定ファイル: Scriptable は自分の iCloud フォルダしか読めないため、置き場所を **iCloud Drive/Scriptable/voice2notebook-config.json** に変更。
- 機能はショートカット版と同じ: サイズ確認（200 MiB）→ トークン更新 → ノートブック一覧（ページングあり）から選択 or 新規作成 → ソース名入力（初期値: 作成日時＋ファイル名）→ アップロード（`audio/mp4`）→ 通知。エラーは API の `error.message` を表示。
- テスト: 純粋なロジック（URL 組み立て・エンコード、パス変換、ページング、名前生成、エラー抽出）は Node の `node:test` で自動テスト。Scriptable 固有の UI・通信部分は実機で確認。
