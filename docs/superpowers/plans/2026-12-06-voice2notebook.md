# Voice2Notebook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** iPhone の録音（最大2時間）を共有メニューからショートカット1回で Gemini Notebook のノートブックにソース追加できるようにする。PC 側の一回限りのセットアップツールと、ショートカット組み立て手順書を作る。

**Architecture:** PC 用 Python CLI（`auth` / `list` / `upload`）が OAuth 認可で refresh_token を取得して設定ファイルを出力し、API 疎通と 2時間 m4a の検証スパイクにも使う。iPhone 側はショートカットが設定ファイルを読み、トークン更新 → ノートブック選択 → アップロードを行う。ショートカットは Windows から生成できないため、成果物は手順書。

**Tech Stack:** Python 3.14、`requests`、`google-auth-oauthlib`、`pytest`、`responses`（HTTP モック）。iOS ショートカット。

**Spec:** `docs/superpowers/specs/2026-12-06-voice2notebook-design.md`

## Global Constraints

- API ベース URL: `https://notebook.googleapis.com`。アップロードは `https://notebook.googleapis.com/upload/v1/notebooks/{id}/sources:upload?uploadType=media&source.displayName=<URLエンコード名>`。
- 全 API リクエストに `Authorization: Bearer <access_token>` と `x-goog-user-project: <project_id>` を付ける。
- OAuth スコープ: `https://www.googleapis.com/auth/notebook`。トークン更新: `POST https://oauth2.googleapis.com/token`（`grant_type=refresh_token`）。
- アップロード上限 200 MiB（209,715,200 バイト）。超える場合は送信前にエラー。
- 設定ファイル名 `voice2notebook-config.json`、キーは `client_id`, `client_secret`, `refresh_token`, `project_id` の4つ。
- 秘密情報（client_secret.json、設定ファイル）は git に入れない（`.gitignore`）。
- 利用者向け文言・手順書は日本語。
- ショートカット本体に秘密情報を書かない（iCloud Drive `/Shortcuts/voice2notebook-config.json` から読む）。

## Review Focus

- ソース名に日本語・空白・`&` などを含む → URL エンコードされて正しく付く（Task 3 `test_upload_encodes_japanese_display_name`）。
- 「ロスレス」録音などで 200 MiB 超 → 送信せずに分かりやすいエラー（Task 3 `test_upload_rejects_oversize_file`、Task 6 ショートカットでもサイズ確認）。
- refresh_token 失効・取り消し（`invalid_grant`）→ 「`auth` を再実行」と案内（Task 2 `test_refresh_invalid_grant_raises_reauth`）。
- ノートブックが 50 件超 → ページングで全件取得（Task 2 `test_list_notebooks_follows_page_token`）。
- アップロードは受け付けたが処理が `FAILED` → CLI が非ゼロ終了で状態を表示（Task 4 `test_upload_command_exit_code_on_failed`）。

---

### Task 1: プロジェクト骨格と設定ファイル

**Files:**
- Create: `.gitignore`, `requirements.txt`, `tools/voice2notebook/__init__.py`, `tools/voice2notebook/config.py`
- Test: `tests/test_config.py`, `tests/conftest.py`（`tools` を `sys.path` に追加）

**Interfaces:**
- Produces: `Config`（dataclass: `client_id: str, client_secret: str, refresh_token: str, project_id: str`）、`load_config(path: Path) -> Config`、`save_config(config: Config, path: Path) -> None`、`ConfigError(Exception)`。

- [ ] **Step 1:** `git init`。`.gitignore` に `client_secret*.json`, `voice2notebook-config.json`, `__pycache__/`, `.venv/` を書く。`requirements.txt`: `requests`, `google-auth-oauthlib`, `pytest`, `responses`。`py -m venv .venv` → `.venv\Scripts\pip install -r requirements.txt`。
- [ ] **Step 2: 失敗するテストを書く**
  - `test_roundtrip`: `save_config` → `load_config` で同じ `Config`。
  - `test_missing_key_raises`: `refresh_token` 欠落の JSON → `ConfigError`、メッセージに `refresh_token` を含む。
  - `test_missing_file_raises`: 存在しないパス → `ConfigError`。
- [ ] **Step 3:** `.venv\Scripts\pytest tests/test_config.py -v` → FAIL（import エラー）。
- [ ] **Step 4:** `config.py` を実装（JSON は UTF-8、`indent=2`）。
- [ ] **Step 5:** 同コマンドで PASS。
- [ ] **Step 6:** commit `feat: config file load/save`

### Task 2: トークン更新とノートブック一覧

**Files:**
- Create: `tools/voice2notebook/api.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `Config`。
- Produces: `ReauthRequired(Exception)`、`ApiError(Exception)`（属性 `status: int`, `message: str`。メッセージは応答 JSON の `error.message`、なければ本文）、`refresh_access_token(config: Config, session: requests.Session | None = None) -> str`、`class NotebookClient(access_token: str, project_id: str, session: requests.Session | None = None)`、`NotebookClient.list_notebooks() -> list[dict]`（各要素は API の notebook オブジェクト。`name`, `displayName` を含む）。

- [ ] **Step 1: 失敗するテストを書く**（`responses` でモック）
  - `test_refresh_returns_access_token`: token エンドポイントが `{"access_token":"AT"}` → `"AT"`。送信 form に `grant_type=refresh_token` と4つの値。
  - `test_refresh_invalid_grant_raises_reauth`: 400 `{"error":"invalid_grant"}` → `ReauthRequired`。
  - `test_list_notebooks_sends_headers`: リクエストに `Authorization: Bearer AT` と `x-goog-user-project: proj`、`pageSize=100`。
  - `test_list_notebooks_follows_page_token`: 1ページ目 `nextPageToken: "t2"` → 2ページ目を `pageToken=t2` で取得、合計件数が両ページの和。
  - `test_api_error_message`: 403 `{"error":{"message":"denied"}}` → `ApiError(status=403, message="denied")`。
- [ ] **Step 2:** `pytest tests/test_api.py -v` → FAIL。
- [ ] **Step 3:** `api.py` に上記を実装。
- [ ] **Step 4:** PASS。
- [ ] **Step 5:** commit `feat: token refresh and notebook listing`

### Task 3: アップロードと処理待ち

**Files:**
- Modify: `tools/voice2notebook/api.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Produces:
  - `MAX_UPLOAD_BYTES = 209_715_200`
  - `guess_mime(path: Path) -> str`（`.m4a`→`audio/mp4`, `.mp3`→`audio/mpeg`, `.wav`→`audio/wav`, その他→`mimetypes` の結果、不明なら `ValueError`）
  - `NotebookClient.upload_source(notebook_id: str, path: Path, display_name: str, mime: str) -> dict`（応答の `source` オブジェクトを返す。`notebook_id` は `notebooks/xxx` でも `xxx` でも可）
  - `NotebookClient.get_source(source_name: str) -> dict`（`GET /v1/{source_name}`）
  - `NotebookClient.wait_until_done(source_name: str, interval: float = 10, timeout: float = 1800, sleep=time.sleep) -> dict`（`state` が `ACTIVE` か `FAILED` になったら返す。timeout 超過で `TimeoutError`）

- [ ] **Step 1: 失敗するテストを書く**
  - `test_upload_sends_raw_bytes_and_mime`: 本文がファイルのバイト列と一致、`Content-Type: audio/mp4`、URL に `uploadType=media`。
  - `test_upload_encodes_japanese_display_name`: `display_name="2026-12-06 10:00 定例 & 雑談"` → クエリ `source.displayName` をデコードすると元の文字列と一致。
  - `test_upload_accepts_prefixed_notebook_id`: `"notebooks/abc"` と `"abc"` が同じ URL になる。
  - `test_upload_rejects_oversize_file`: `MAX_UPLOAD_BYTES + 1` バイトのファイル（`truncate` で作成）→ `ValueError`、HTTP 呼び出し 0 回。
  - `test_wait_until_done_returns_on_active`: `PROCESSING`→`ACTIVE` の順に返す → 2回呼んで `ACTIVE` の dict、`sleep` は 1回。
  - `test_wait_until_done_timeout`: 常に `PROCESSING`、`interval=1, timeout=2`、`sleep` をダミー（呼ばれた秒数を加算する偽時計と `time` 注入でも可）→ `TimeoutError`。
  - `test_guess_mime`: `.m4a`/`.MP3`/`.wav` の対応。
- [ ] **Step 2:** FAIL を確認。
- [ ] **Step 3:** 実装。アップロード本文はファイルオブジェクトをそのまま `data=` に渡してストリーミング、`timeout=(10, 600)`。
- [ ] **Step 4:** PASS。
- [ ] **Step 5:** commit `feat: source upload and processing wait`

### Task 4: CLI（auth / list / upload）

**Files:**
- Create: `tools/voice2notebook/cli.py`, `tools/voice2notebook/__main__.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: Task 1〜3 の全関数。
- Produces: `main(argv: list[str] | None = None) -> int`。実行は `cd tools; ..\.venv\Scripts\python -m voice2notebook <command>`。
  - `auth --client-secret PATH --project-id ID [--out PATH]`：`InstalledAppFlow.from_client_secrets_file(..., scopes=[notebook スコープ]).run_local_server(port=0, access_type="offline", prompt="consent")` → `Config` を保存（既定 `voice2notebook-config.json`）。保存先パスを表示。
  - `list [--config PATH]`：`displayName<TAB>name` を1行ずつ表示。
  - `upload FILE --notebook ID [--name NAME] [--mime MIME] [--no-wait] [--config PATH]`：名前の既定はファイル名（拡張子なし）。待機ありなら最終 `state` を表示。
  - 終了コード: 成功 0、`FAILED`/`ApiError`/`ValueError`/`TimeoutError` は 1、`ReauthRequired`/`ConfigError` は 2（メッセージ「auth を再実行してください」）。

- [ ] **Step 1: 失敗するテストを書く**（`NotebookClient` と `refresh_access_token` を monkeypatch）
  - `test_list_command_prints_notebooks`: 2件 → 標準出力2行、終了 0。
  - `test_upload_command_exit_code_on_failed`: `wait_until_done` が `{"state":"FAILED"}` → 終了 1、出力に `FAILED`。
  - `test_upload_command_passes_mime_override`: `--mime audio/x-m4a` が `upload_source` に渡る。
  - `test_reauth_exit_code`: `refresh_access_token` が `ReauthRequired` → 終了 2、出力に `auth`。
- [ ] **Step 2:** FAIL を確認。
- [ ] **Step 3:** 実装（`auth` は自動テストなし。ブラウザを使うため Task 5 で実機確認）。
- [ ] **Step 4:** `pytest -v` 全体 PASS。
- [ ] **Step 5:** commit `feat: CLI commands auth/list/upload`

### Task 5: セットアップ手順書と検証スパイク（ユーザー作業あり・ここで一旦停止）

**Files:**
- Create: `docs/setup.md`
- Modify: `docs/superpowers/specs/2026-12-06-voice2notebook-design.md`（検証結果を追記）

- [ ] **Step 1:** `docs/setup.md` を書く。内容：notebook.google.com に一度ログイン／GCP プロジェクト作成／`notebook.googleapis.com` 有効化／OAuth 同意画面（外部、スコープ追加、**本番に公開**して7日失効を回避、未検証警告の進み方）／デスクトップ用 OAuth クライアント作成と `client_secret.json` の置き場所／venv 作成と `auth`・`list` 実行／ボイスメモを「圧縮」設定にする方法／`voice2notebook-config.json` を iCloud Drive `/Shortcuts/` に置く方法（Windows 版 iCloud またはメールで自分に送って「ファイル」に保存）。
- [ ] **Step 2:** commit `docs: setup guide`
- [ ] **Step 3（ユーザー）:** 手順書どおり `auth` → `list` を実行し、一覧が出ることを確認。
- [ ] **Step 4（ユーザー）:** 実際の約2時間のボイスメモ m4a を PC に移し、`upload FILE --notebook ID` を実行（既定 `audio/mp4`）。400 なら `--mime audio/x-m4a` で再試行。最終 `state` とファイルサイズ、所要時間を報告。
- [ ] **Step 5:** 結果を設計書に追記し commit `docs: record spike result`。
  - `ACTIVE` → 確定 MIME を Task 6 で使う。
  - 両 MIME で 400、または `FAILED` → 設計書の決定どおり「分割送信」が必要。Task 6 に進む前に分割手段（ショートカットのメディア操作で約1時間ずつ切れるか）を調べ、この計画に分割タスクを追記してユーザーに確認する。分割でも無理ならユーザーに報告して停止。

### Task 6: ショートカット組み立て手順書（ユーザー作業あり）

**Files:**
- Create: `docs/shortcut.md`

**Interfaces:**
- Consumes: Task 5 で確定した MIME、Global Constraints の URL・ヘッダー・設定ファイル。

- [ ] **Step 1:** `docs/shortcut.md` を書く。ショートカット名「ノートブックに送る」、設定「共有シートに表示」（受け入れ：ファイル、メディア）。アクションを番号付きで1つずつ記述：
  1. 入力がなければ「ファイルを選択」。
  2. 「ファイルの詳細を取得：ファイルサイズ」→ 200MB 超なら「録音を圧縮設定にしてください」と表示して終了。
  3. iCloud Drive `Shortcuts/voice2notebook-config.json` を「ファイルを取得」→「辞書を取得」。
  4. 「URL の内容を取得」POST `https://oauth2.googleapis.com/token`（フォーム：4項目）→ `access_token` がなければ「PC で auth を再実行してください」と表示して終了。
  5. 「URL の内容を取得」GET `/v1/notebooks?pageSize=100`（ヘッダー2つ）→ `notebooks` の `displayName` で「リストから選択」→ 対応する `name` を取り出す。
  6. 「テキストを要求」初期値 `yyyy-MM-dd HH:mm <ファイル名>`（「日付をフォーマット」＋「名前」）。
  7. 「URL エンコード」→ アップロード URL を組み立て、「URL の内容を取得」POST、本文「ファイル」、ヘッダー `Content-Type`（確定 MIME）＋2つ。
  8. 応答の `source.name` があれば通知「アップロード完了（文字起こし処理中）: <ノートブック名>」、なければ `error.message` を表示。
  - 末尾にトラブルシューティング（401/403/400/通信断）。
- [ ] **Step 2:** commit `docs: shortcut build guide`
- [ ] **Step 3（ユーザー）:** iPhone で組み立て、短い録音（1分）→ 2時間録音の順に共有メニューから実行。Gemini Notebook アプリでソースが追加され文字起こしが見えることを確認。日本語を含むソース名でも確認。
- [ ] **Step 4:** 不具合があれば手順書を修正し commit `docs: fix shortcut guide`。
