# Scriptable 版「Voice2Notebook」の入れ方

ボイスメモの共有メニューから録音を渡すと、選んだ（または新しく作った）Gemini Notebook のノートブックにソースとして追加します。ショートカットを組み立てる必要はありません。

> 前提: [setup.md](setup.md) の手順1〜7（`auth` で設定ファイル作成）が済んでいること。

## 1. Scriptable を入れる

App Store で **Scriptable**（開発者: Simon B. Støvring、無料）をインストールし、一度起動します。設定で iCloud が有効になっていることを確認します（スクリプトと設定ファイルを iCloud Drive/Scriptable に置くため）。

## 2. 設定ファイルを置く

PC の `tools\voice2notebook-config.json` を iPhone の **iCloud Drive/Scriptable/** に置きます（`Shortcuts` フォルダではありません）。

- Windows 版 iCloud があれば、エクスプローラーの `iCloud Drive\Scriptable\` にコピー。
- 無ければメールで自分に送り、iPhone の「ファイル」アプリで iCloud Drive → Scriptable に保存してからメールを削除。
- ⚠ このファイルは Google アカウントの鍵です。他人に渡さないでください。

## 3. スクリプトを入れる

どちらか一方で:

- **A. ファイルで**: リポジトリの `scriptable/Voice2Notebook.js` を iCloud Drive/Scriptable/ にコピー（手順2と同じ方法）。Scriptable を開くと一覧に「Voice2Notebook」が出ます。
- **B. 貼り付けで**: iPhone の Safari で GitHub の [Voice2Notebook.js（Raw）](https://raw.githubusercontent.com/hoshinoatsunori-ui/voice2notebook/main/scriptable/Voice2Notebook.js) を開いて全文コピー → Scriptable で「＋」→ 貼り付け → 上部のタイトルを `Voice2Notebook` に変更 →「完了」。

## 4. 共有メニューの設定（重要）

Scriptable のスクリプト一覧で Voice2Notebook を長押し →「詳細」（または編集画面の下の設定アイコン）:

1. **Share Sheet Inputs（共有シートの入力）** で **File URLs** をオン（他はオフで可）。
2. **Always Run in App（常にアプリで実行）** は **オフ**。
   - オンにすると共有メニューが閉じるだけで何も起きません（実機で確認）。オフのままで、スクリプトが自動で Scriptable アプリに引き継ぎます。
3. 初回に通知の許可を求められたら **許可** する（引き継ぎ用の通知に使います）。

## 5. 使い方

1. ボイスメモで録音を選ぶ → 共有ボタン → 下の一覧をスクロールして **Run Script**（「スクリプトを実行」）→ **Voice2Notebook**。
   - ⚠ 上段のアプリアイコン列にある「Scriptable」ではありません（そちらはファイルを渡すだけで、何も起きずに閉じます）。
   - 「Run Script」が無ければ、一覧の一番下「アクションを編集…」から追加。
2. **30MB 以下（圧縮設定で約1時間まで）の録音**: そのまま送り先のノートブック一覧が出るので選ぶ（新しく作るなら「＋ 新しいノートブック」→ 名前を入力）。
3. **30MB を超える録音**: 共有メニューではメモリが足りないため、「録音を受け取りました」と出る → OK で閉じる → **届いた通知をタップ** するか **Scriptable を開いて Voice2Notebook を実行** → 「受け取った録音があります」から録音を選ぶ → ノートブックを選ぶ。
   - 録音は一時的に iCloud Drive/Scriptable/Voice2Notebook-inbox/ にコピーされ、送信が終わると削除されます。溜まったら一覧の「受け取り分をすべて削除」で消せます。
4. ソース名を確認（初期値: 録音日時＋ファイル名）→ OK。
5. 「アップロード完了」と出たら終わり。2時間の録音は送信に数分かかるので、それまで Scriptable を開いたままにしてください。
   - 完了時に **よく使うプロンプトがクリップボードにコピー** されます。
   - Scriptable アプリで送った場合は「ノートブックを開く」で送り先のノートブックが開きます。共有メニューから送った場合は、OK で閉じた数秒後に届く **完了通知をタップ** すると開きます（見逃したら通知センターから）。
   - 文字起こしが終わったら（数分）、チャット欄を **長押し →「ペースト」** で貼り付けて送信します（チャット欄に自動では入りません。初回は「ペーストを許可」を選ぶ）。
   - 共有メニューからはノートブックを自動で開けません（iOS の制限）。通知を1回タップしてください。
6. 文字起こしの完了は Gemini Notebook アプリで確認します。

Scriptable を直接開いて Voice2Notebook を実行した場合は、ファイル選択画面から録音を選べます。

最初は **1分程度の短い録音** で試し、ソース名に `定例 & 雑談 a+b` のような記号を入れて正しく付くかも確認してください。

## プロンプトを変える

Scriptable で Voice2Notebook を開き、先頭近くの `const PROMPT =` の文字列を書き換えます。`
` は改行です。コピーが不要なら `const PROMPT = "";` にします。

## うまくいかないとき

| 表示 | 対処 |
|---|---|
| 設定ファイルがありません | iCloud Drive/Scriptable/ に `voice2notebook-config.json` があるか確認 |
| ログイン用の鍵が無効です | 同意画面が「テスト中」だと7日で失効。PC で `auth` を再実行し、設定ファイルを置き直す |
| ノートブック一覧を取得できませんでした: HTTP 403 | Workspace アカウント、API が無効、プロジェクト ID 違いのいずれか（setup.md 手順2〜3） |
| HTTP 404 Account not found | https://notebook.google.com に一度ログイン |
| ファイルが大きすぎます | ボイスメモの音質を「圧縮」にして録音（setup.md 手順8） |
| 共有しても何も出ずに閉じる | 上段の「Scriptable」アイコンではなく、下の一覧の「Run Script」を選ぶ |
| 共有しても「録音を受け取りました」が出ずに閉じる | 手順4の「Always Run in App」を **オフ** にする |
| 通知が届かない | Scriptable を手で開いて Voice2Notebook を実行（受け取った録音が一覧に出ます）。通知を使うなら「設定」→「通知」→ Scriptable を許可 |
| 送らずにキャンセルした録音 | Voice2Notebook-inbox に残り、次に手で実行したときの一覧に出ます。不要なら「ファイル」アプリで削除 |
| 受け取った録音が見つかりません | 同じ通知を2回タップした等。もう一度共有からやり直す |
| アップロードに失敗しました | 表示されたメッセージを開発者に伝える。電波の良い場所で再実行（録音はボイスメモに残っています） |
