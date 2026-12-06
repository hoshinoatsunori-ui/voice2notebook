# ショートカット「ノートブックに送る」の作り方

ボイスメモなどの共有メニューから録音を渡すと、選んだ Gemini Notebook のノートブックにソースとして追加するショートカットです。

> 前提: [setup.md](setup.md) を済ませ、`voice2notebook-config.json` が iPhone の **iCloud Drive/Shortcuts/** にあること。
>
> ⚠ アップロード時の Content-Type は **`audio/mp4`（暫定）** です。setup.md 手順 8 の検証結果で変わった場合はアクション 15 の値を合わせてください。

アクション名は iOS のバージョンにより少し異なることがあります（括弧内は英語表示名）。

## 0. ショートカットを作る

1. 「ショートカット」アプリ →「＋」→ 名前を **ノートブックに送る** にする。
2. 下の「ⓘ」（詳細）→ **共有シートに表示** をオン。受け入れる種類は **ファイル** と **メディア** のみにする。
3. 一番上の「入力を受け取る」で、入力がない場合は **「続行」→「ファイルを選択」**（Ask For Files）を選ぶ（ショートカット単体で起動したときにファイルを選べるように）。

以下、上から順にアクションを追加します。`[ ]` はマジック変数（前のアクションの結果）を差し込む箇所です。

## 1. ファイルサイズを確認

1. **ファイルの詳細を取得**（Get Details of Files）: `[ショートカットの入力]` の **ファイルサイズ**。
2. **if 文**（If）: `[ファイルサイズ]` が **次より大きい** `200 MB`
   - 中に **警告を表示**（Show Alert）:「ファイルが200MBを超えています。ボイスメモの音質を『圧縮』にして録音してください。」
   - その下に **ショートカットを停止**（Stop This Shortcut）。
   - 「if 文の終了」。

## 2. 設定ファイルを読む

3. **ファイルを取得**（Get File from Folder）: フォルダ **Shortcuts**、パス `voice2notebook-config.json`、「見つからない場合エラー」オン。
4. **辞書を取得**（Get Dictionary from Input）: `[ファイル]`。→ 変数名 **設定** に設定（**変数を設定**／Set Variable）。

## 3. アクセストークンを取得

5. **URL の内容を取得**（Get Contents of URL）
   - URL: `https://oauth2.googleapis.com/token`
   - 方法: **POST**、本文を要求: **フォーム**
   - フィールド（すべてテキスト）:
     - `grant_type` = `refresh_token`
     - `client_id` = `[設定]` の `client_id`（辞書の値を取得で取り出すか、変数をタップ→キーを指定）
     - `client_secret` = `[設定]` の `client_secret`
     - `refresh_token` = `[設定]` の `refresh_token`
6. **辞書の値を取得**（Get Dictionary Value）: キー `access_token` → 変数 **トークン** に設定。
7. **if 文**: `[トークン]` が **値がない**
   - **警告を表示**:「ログイン用の鍵が無効です。PC で auth を再実行し、設定ファイルを置き直してください。」
   - **ショートカットを停止**。
   - 「if 文の終了」。

## 4. ノートブックを選ぶ

8. **URL の内容を取得**
   - URL: `https://notebook.googleapis.com/v1/notebooks?pageSize=100`
   - 方法: **GET**
   - ヘッダー:
     - `Authorization` = `Bearer [トークン]`（「Bearer」の後に半角スペース）
     - `x-goog-user-project` = `[設定]` の `project_id`
9. **辞書の値を取得**: キー `notebooks`。
10. **辞書**（Dictionary）アクションを空のまま追加 → 変数 **一覧** に設定。
11. **各項目を繰り返す**（Repeat with Each）: `[辞書の値]`（notebooks）
    - **辞書の値を設定**（Set Dictionary Value）: 辞書 `[一覧]` の キー `[繰り返し項目].displayName` を 値 `[繰り返し項目].name` に設定 → **変数を設定**: 一覧
    - 「繰り返しの終了」。
12. **リストから選択**（Choose from List）: `[一覧]`、プロンプト「送り先のノートブック」。（辞書を渡すとノートブック名が並びます）
13. **辞書の値を取得**: 辞書 `[一覧]`、キー `[選択された項目]` → 変数 **ノートブックID** に設定（`notebooks/xxxx` の形）。

> 同じ名前のノートブックが複数あると1つにまとまります。名前を変えて区別してください。

## 5. ソース名を決める

14. **ファイルの詳細を取得**: `[ショートカットの入力]` の **作成日**。→ **日付をフォーマット**（Format Date）: カスタム `yyyy-MM-dd HH:mm`。
    → **入力を要求**（Ask for Input）: テキスト、プロンプト「ソース名」、デフォルト `[フォーマットされた日付] [ショートカットの入力].名前`（名前は拡張子なし）→ 変数 **ソース名**。
    → **URL エンコード**（URL Encode）: `[ソース名]` → 変数 **エンコード名**。

## 6. アップロード

15. **URL の内容を取得**
    - URL: `https://notebook.googleapis.com/upload/v1/[ノートブックID]/sources:upload?uploadType=media&source.displayName=[エンコード名]`
    - 方法: **POST**
    - ヘッダー:
      - `Authorization` = `Bearer [トークン]`
      - `x-goog-user-project` = `[設定]` の `project_id`
      - `Content-Type` = `audio/mp4`（暫定。検証結果に合わせる）
    - 本文を要求: **ファイル** → `[ショートカットの入力]`
16. **辞書の値を取得**: キー `source` → **if 文**: `[辞書の値]` が **値がある**
    - **通知を表示**（Show Notification）:「アップロード完了（文字起こし処理中）: [選択された項目]」
    - **その他の場合**（Otherwise）
    - **結果を表示**（Show Result）:「アップロードに失敗しました: [URL の内容（手順15）]」
    - 「if 文の終了」。

## 使い方

ボイスメモで録音を選ぶ → 共有 →「ノートブックに送る」→ ノートブックを選ぶ → ソース名を確認して「完了」。2時間の録音は送信に数分かかるので、完了通知まで画面を開いたままにしてください。文字起こしの完了は Gemini Notebook アプリで確認します。

## うまくいかないとき

| 表示 | 原因と対処 |
|---|---|
| 「ログイン用の鍵が無効です」 | 鍵が失効（同意画面が「テスト」のまま、またはアクセス取り消し）。setup.md 手順 4・6 をやり直し、設定ファイルを置き直す |
| `HTTP 401` / `UNAUTHENTICATED` | トークンが正しく付いていない。ヘッダーが `Bearer`＋半角スペース＋トークンか確認 |
| `403` `WORKSPACE_ACCOUNT_NOT_SUPPORTED` | Workspace アカウントで認可している。個人アカウントで auth をやり直す |
| `403` で `x-goog-user-project` 関連 | `project_id` のヘッダー名・値を確認。API が有効か（setup.md 手順 3）確認 |
| `404 Account not found` | https://notebook.google.com に一度ログインする |
| `400 INVALID_ARGUMENT`（形式） | Content-Type を `audio/x-m4a` に変えて試す |
| ファイルが見つからない | 設定ファイルが iCloud Drive/Shortcuts/ に `voice2notebook-config.json` という名前であるか確認 |
| 途中で止まる・通信エラー | 電波の良い場所で再実行（録音はボイスメモに残っています）。重複して追加された場合は Gemini Notebook 側で片方を削除 |
