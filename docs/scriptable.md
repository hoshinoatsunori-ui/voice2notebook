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
2. 「録音を受け取りました」と出たら **Scriptableで続行** を押す（アプリが開かない場合は、届いた通知をタップ）。
   - 録音は一時的に iCloud Drive/Scriptable/Voice2Notebook-inbox/ にコピーされ、送信が終わると削除されます。
3. Scriptable アプリが開き、送り先のノートブック一覧が出るので選ぶ。新しく作るなら「＋ 新しいノートブック」→ 名前を入力。
4. ソース名を確認（初期値: 録音日時＋ファイル名）→ OK。
5. 「アップロード完了」と出たら終わり。2時間の録音は送信に数分かかるので、それまで Scriptable を開いたままにしてください。
6. 文字起こしの完了は Gemini Notebook アプリで確認します。

Scriptable を直接開いて Voice2Notebook を実行した場合は、ファイル選択画面から録音を選べます。

最初は **1分程度の短い録音** で試し、ソース名に `定例 & 雑談 a+b` のような記号を入れて正しく付くかも確認してください。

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
| 「Scriptableで続行」でも通知でもアプリが開かない | Scriptable を手で開いて Voice2Notebook を実行し、ファイル選択で iCloud Drive/Scriptable/Voice2Notebook-inbox/ の録音を選ぶ（送信後は手で削除） |
| 受け取った録音が見つかりません | 同じ通知を2回タップした等。もう一度共有からやり直す |
| アップロードに失敗しました | 表示されたメッセージを開発者に伝える。電波の良い場所で再実行（録音はボイスメモに残っています） |
