"""PC 用コマンド: auth / list / upload。

使い方（tools フォルダで）:
    python -m voice2notebook auth --client-secret client_secret.json --project-id <ID>
    python -m voice2notebook list
    python -m voice2notebook upload <file> --notebook <ID>
"""
import argparse
import json
from pathlib import Path

from .api import ApiError, NotebookClient, ReauthRequired, guess_mime, refresh_access_token
from .config import Config, ConfigError, load_config, save_config

SCOPES = ["https://www.googleapis.com/auth/notebook"]
DEFAULT_CONFIG = "voice2notebook-config.json"


def _client(config_path: str) -> NotebookClient:
    config = load_config(Path(config_path))
    return NotebookClient(refresh_access_token(config), config.project_id)


def cmd_auth(args) -> int:
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(args.client_secret, scopes=SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not creds.refresh_token:
        print("refresh_token が取得できませんでした。もう一度 auth を実行してください。")
        return 1
    out = Path(args.out)
    save_config(Config(creds.client_id, creds.client_secret, creds.refresh_token, args.project_id), out)
    print(f"設定ファイルを保存しました: {out.resolve()}")
    print("このファイルは秘密情報です。iCloud Drive の Shortcuts フォルダに置き、他人に渡さないでください。")
    return 0


def cmd_list(args) -> int:
    for nb in _client(args.config).list_notebooks():
        print(f"{nb.get('displayName', '(名前なし)')}\t{nb['name']}")
    return 0


def cmd_create(args) -> int:
    nb = _client(args.config).create_notebook(args.name)
    print(f"{nb.get('displayName', args.name)}	{nb['name']}")
    return 0


def cmd_upload(args) -> int:
    path = Path(args.file)
    mime = args.mime or guess_mime(path)
    name = args.name or path.stem
    client = _client(args.config)
    print(f"アップロード中: {path.name} ({path.stat().st_size / 1024 / 1024:.1f} MiB, {mime}) → {args.notebook}")
    source = client.upload_source(args.notebook, path, name, mime)
    print(f"受け付けました: {source['name']}")
    if args.no_wait:
        return 0
    print("文字起こし処理の完了を待っています...")
    source = client.wait_until_done(source["name"], timeout=args.timeout)
    state = source.get("state")
    print(f"state: {state}")
    if state == "ACTIVE":
        return 0
    print(json.dumps(source, indent=2, ensure_ascii=False))
    return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="voice2notebook", description="Gemini Notebook に音声をソースとして追加する")
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("auth", help="Google で認可して設定ファイルを作る")
    a.add_argument("--client-secret", required=True)
    a.add_argument("--project-id", required=True)
    a.add_argument("--out", default=DEFAULT_CONFIG)
    a.set_defaults(func=cmd_auth)

    l = sub.add_parser("list", help="ノートブック一覧を表示")
    l.add_argument("--config", default=DEFAULT_CONFIG)
    l.set_defaults(func=cmd_list)

    c = sub.add_parser("create", help="ノートブックを新規作成")
    c.add_argument("name")
    c.add_argument("--config", default=DEFAULT_CONFIG)
    c.set_defaults(func=cmd_create)

    u = sub.add_parser("upload", help="ファイルをアップロード")
    u.add_argument("file")
    u.add_argument("--notebook", required=True, help="notebooks/xxx または xxx")
    u.add_argument("--name", help="ソース名（既定: ファイル名）")
    u.add_argument("--mime", help="Content-Type（既定: 拡張子から判定）")
    u.add_argument("--no-wait", action="store_true", help="処理完了を待たない")
    u.add_argument("--timeout", type=float, default=3600, help="処理完了を待つ最大秒数（既定: 3600）")
    u.add_argument("--config", default=DEFAULT_CONFIG)
    u.set_defaults(func=cmd_upload)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ReauthRequired, ConfigError) as e:
        print(f"エラー: {e}\n→ auth を再実行してください（docs/setup.md 参照）。")
        return 2
    except (ApiError, ValueError, TimeoutError, OSError) as e:
        print(f"エラー: {e}")
        return 1
