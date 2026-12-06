"""Gemini Notebook API の最小クライアント。"""
import mimetypes
import time
from pathlib import Path
from urllib.parse import quote

import requests

from .config import Config

TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = "https://notebook.googleapis.com"
MAX_UPLOAD_BYTES = 209_715_200  # 200 MiB
DONE_STATES = ("ACTIVE", "FAILED")

_AUDIO_MIME = {".m4a": "audio/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav"}


def guess_mime(path: Path) -> str:
    ext = Path(path).suffix.lower()
    if ext in _AUDIO_MIME:
        return _AUDIO_MIME[ext]
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        raise ValueError(f"ファイル形式を判定できません: {path}。--mime で指定してください。")
    return mime


def _notebook_path(notebook_id: str) -> str:
    return notebook_id if notebook_id.startswith("notebooks/") else f"notebooks/{notebook_id}"


class ReauthRequired(Exception):
    """refresh_token が無効。PC で auth を再実行する必要がある。"""


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.message = message


def _raise_for(resp: requests.Response) -> None:
    if resp.ok:
        return
    try:
        message = resp.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        message = resp.text
    raise ApiError(resp.status_code, message)


def refresh_access_token(config: Config, session: requests.Session | None = None) -> str:
    s = session or requests.Session()
    resp = s.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "client_id": config.client_id,
            "client_secret": config.client_secret,
            "refresh_token": config.refresh_token,
        },
        timeout=30,
    )
    if resp.status_code in (400, 401):
        try:
            error = resp.json().get("error")
        except ValueError:
            error = None
        if error in ("invalid_grant", "invalid_client", "unauthorized_client"):
            raise ReauthRequired(f"トークン更新に失敗しました ({error})。PC で auth を再実行してください。")
    _raise_for(resp)
    return resp.json()["access_token"]


class NotebookClient:
    def __init__(self, access_token: str, project_id: str, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "x-goog-user-project": project_id,
        }

    def list_notebooks(self) -> list[dict]:
        notebooks: list[dict] = []
        params = {"pageSize": 100}
        while True:
            resp = self.session.get(f"{API_BASE}/v1/notebooks", headers=self.headers, params=params, timeout=30)
            _raise_for(resp)
            body = resp.json()
            notebooks.extend(body.get("notebooks", []))
            token = body.get("nextPageToken")
            if not token:
                return notebooks
            params = {"pageSize": 100, "pageToken": token}

    def create_notebook(self, display_name: str) -> dict:
        resp = self.session.post(
            f"{API_BASE}/v1/notebooks", headers=self.headers, json={"display_name": display_name}, timeout=30
        )
        _raise_for(resp)
        return resp.json()

    def upload_source(self, notebook_id: str, path: Path, display_name: str, mime: str) -> dict:
        path = Path(path)
        size = path.stat().st_size
        if size > MAX_UPLOAD_BYTES:
            raise ValueError(
                f"ファイルが大きすぎます（{size / 1024 / 1024:.1f} MiB）。上限は 200 MiB です。"
            )
        url = (
            f"{API_BASE}/upload/v1/{_notebook_path(notebook_id)}/sources:upload"
            f"?uploadType=media&source.displayName={quote(display_name, safe='')}"
        )
        headers = {**self.headers, "Content-Type": mime}
        with open(path, "rb") as f:
            resp = self.session.post(url, headers=headers, data=f, timeout=(10, 600))
        _raise_for(resp)
        try:
            return resp.json()["source"]
        except (ValueError, KeyError, TypeError):
            raise ApiError(resp.status_code, f"想定外の応答です: {resp.text}")

    def get_source(self, source_name: str) -> dict:
        resp = self.session.get(f"{API_BASE}/v1/{source_name}", headers=self.headers, timeout=30)
        _raise_for(resp)
        return resp.json()

    def wait_until_done(self, source_name: str, interval: float = 10, timeout: float = 1800, sleep=time.sleep) -> dict:
        waited = 0.0
        while True:
            source = self.get_source(source_name)
            if source.get("state") in DONE_STATES:
                return source
            if waited + interval > timeout:
                raise TimeoutError(f"{timeout:.0f} 秒待っても処理が終わりませんでした（state={source.get('state')}）")
            sleep(interval)
            waited += interval
