# voice2notebook

iPhone の録音（最大2時間）を、共有メニューからショートカット1回で Gemini Notebook のノートブックにソースとして追加するためのツール一式。

- [docs/setup.md](docs/setup.md) — PC で一度だけ行うセットアップ（Google Cloud / OAuth / 設定ファイル作成 / 検証）
- [docs/scriptable.md](docs/scriptable.md) — **iPhone 側（推奨）**: Scriptable 用スクリプト `scriptable/Voice2Notebook.js` の入れ方
- [docs/shortcut.md](docs/shortcut.md) — iPhone 側（代替）: ショートカット「ノートブックに送る」を手で組み立てる方法
- `tools/voice2notebook` — PC 用 CLI（`auth` / `list` / `create` / `upload`）

Gemini Notebook API（Early Access Public Preview・個人 Google アカウントのみ）を使用します。

## 開発

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pytest
npm test   # Scriptable スクリプトのロジック
```
