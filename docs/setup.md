# セットアップ手順（PC で一度だけ）

iPhone のショートカットから Gemini Notebook にアップロードするための準備です。所要時間は 20〜30 分ほどです。

> 前提: **個人の Google アカウント（@gmail.com）** を使います。Workspace（会社・学校）アカウントは API が使えません。

## 1. Gemini Notebook に一度ログインする

ブラウザで https://notebook.google.com を開き、使うアカウントでログインします（一度も開いていないと API が「アカウントが見つからない」エラーになります）。

## 2. Google Cloud プロジェクトを作る

1. https://console.cloud.google.com を開き、同じアカウントでログイン。
2. 上部のプロジェクト選択 →「新しいプロジェクト」→ 名前（例: `voice2notebook`）で作成。
3. 作成したプロジェクトの **プロジェクト ID**（例: `voice2notebook-123456`）をメモ。

## 3. Gemini Notebook API を有効にする

「API とサービス」→「ライブラリ」で **Gemini Notebook API**（`notebook.googleapis.com`）を検索 →「有効にする」。

## 4. OAuth 同意画面を設定する

「Google Auth Platform」（または「API とサービス」→「OAuth 同意画面」）で:

1. 初回は「概要」の **「開始」** から設定する: アプリ名（例: `voice2notebook`）、ユーザー サポートメール（自分のアドレス）→ 対象 **外部** → 連絡先（自分のアドレス）→ 同意して「作成」。
   - 「ブランディング」画面の「保存」は、何か変更したときだけ押せる。押せなくても、上部にアプリ名とサポートメールが入っていれば保存済み。
2. **対象（Audience）**: ユーザーの種類が **外部** になっていることを確認。「テストユーザー」の「Add users」で自分のアドレスを追加。
   - 「不適格なアカウントは追加されません」と出る場合は、ブランディングの設定が未完了のことがある。手順1をやり直してから再度追加。
3. **データアクセス**: 「スコープを追加または削除」→ 下の手入力欄に `https://www.googleapis.com/auth/notebook` →「テーブルに追加」→「更新」→「保存」。
4. **本番公開のための準備（ブランディング）**: アプリを公開するには、次の3つも必要（空欄だと「アプリを公開」が押せず「ブランディング ページで構成を完了する必要があります」と出る）。
   - アプリケーションのホームページ
   - アプリケーション プライバシー ポリシー リンク
   - 承認済みドメイン（上2つの URL のドメイン）

   このリポジトリでは GitHub Pages（`gh-pages` ブランチ）で用意済み:
   - ホームページ: `https://hoshinoatsunori-ui.github.io/voice2notebook/`
   - プライバシーポリシー: `https://hoshinoatsunori-ui.github.io/voice2notebook/privacy.html`
   - 承認済みドメイン: `hoshinoatsunori-ui.github.io`（`github.io` のサブドメインなので、ドメインの購入や所有確認は不要）

   自分で別に作る場合は、リポジトリを fork して `gh-pages` ブランチの2ファイルを書き換え、GitHub Pages を有効にする。ロゴと利用規約リンクは空欄のままでよい（ロゴを入れると審査が必要になる）。
5. **対象（Audience）** で **「アプリを公開」→「本番環境」** にする。
   - ⚠ 「テスト中」のままだと、取得した鍵が **7日で失効** し、毎週 `auth` のやり直しが必要になります。
   - 本番にしても Google の審査は不要です（自分だけが使うため）。ログイン時に「このアプリは Google で確認されていません」と出ますが、手順 6 で通過できます。
   - テスト中に作った鍵は7日で切れるので、公開後に手順 6 の `auth` をやり直す。

## 5. OAuth クライアントを作る

「クライアント」（または「認証情報」）→「クライアントを作成」→ 種類 **デスクトップ アプリ** → 作成 → **JSON をダウンロード**。

ダウンロードしたファイルを `client_secret.json` という名前で、このリポジトリの `tools` フォルダに置きます（git には入らない設定済み）。

## 6. 認可して設定ファイルを作る

PowerShell でリポジトリのフォルダを開き:

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
cd tools
..\.venv\Scripts\python -m voice2notebook auth --client-secret client_secret.json --project-id <プロジェクトID>
```

ブラウザが開くので:
1. アカウントを選ぶ。
2. 「このアプリは Google で確認されていません」→「詳細」→「voice2notebook（安全ではないページ）に移動」。
3. Gemini Notebook へのアクセスを許可。

`設定ファイルを保存しました: ...\tools\voice2notebook-config.json` と出れば成功です。

## 7. 疎通確認

```powershell
..\.venv\Scripts\python -m voice2notebook list
```

自分のノートブックが `名前<TAB>notebooks/xxxx` の形で表示されれば OK。

## 8. 検証: 実際の2時間録音を送ってみる

ショートカットを作る前に、ボイスメモの形式（m4a）と2時間の長さが受け付けられるかを確認します。

1. iPhone の「設定」→「アプリ」→「ボイスメモ」→「オーディオの音質」を **圧縮** にしておく（ロスレスだと2時間で 200MB を超えることがあります）。
2. ボイスメモで約2時間の録音を選び、共有 →「"ファイル"に保存」→ iCloud Drive に保存。PC の iCloud Drive（または USB・メールなど）から `tools` フォルダにコピー。
3. テスト用ノートブックの ID（手順 7 の `notebooks/xxxx`）を指定してアップロード:

```powershell
..\.venv\Scripts\python -m voice2notebook upload 録音.m4a --notebook notebooks/xxxx --name "検証 2時間"
```

4. 最後に `state: ACTIVE` と出れば成功（文字起こしの完了まで最大1時間待ちます。足りなければ `--timeout 7200` のように秒数を指定）。失敗時は理由を含む応答がそのまま表示されます。Gemini Notebook でソースが追加され、文字起こしが見えるか確認します。
5. `HTTP 400` で形式エラーが出た場合は MIME を変えて再試行:

```powershell
..\.venv\Scripts\python -m voice2notebook upload 録音.m4a --notebook notebooks/xxxx --name "検証 2時間" --mime audio/x-m4a
```

**結果（成功した MIME / 失敗時のメッセージ、ファイルサイズ、処理にかかった時間）を開発者（Claude）に伝えてください。** 結果に応じてショートカット手順書を確定します。

## 9. 設定ファイルを iPhone に置く

> **Scriptable 版（推奨）を使う場合は、置き場所は iCloud Drive/Scriptable/ です。[scriptable.md](scriptable.md) の手順2に従ってください。** 以下はショートカット版の場合です。

`tools\voice2notebook-config.json` を iPhone の **iCloud Drive の `Shortcuts` フォルダ** に置きます。

- おすすめ: Windows 版 iCloud を入れている場合、エクスプローラーの `iCloud Drive\Shortcuts\` にコピー。
- iCloud が無い場合: USB で iPhone に転送し、「ファイル」アプリで `iCloud Drive/Shortcuts/` に移動。
- ⚠ このファイルは **あなたの Google アカウントで Gemini Notebook を操作できる鍵** です。他人に渡したり、git に入れたりしないでください。漏れた場合は Google Cloud コンソールでクライアントを削除して作り直します。

## 鍵が切れた・エラーになったとき

- `auth を再実行してください` と出たら、手順 6 をもう一度実行し、新しい設定ファイルを iPhone に置き直します。
- Google アカウントのパスワード変更や、https://myaccount.google.com/permissions でアクセスを取り消した場合も同様です。
