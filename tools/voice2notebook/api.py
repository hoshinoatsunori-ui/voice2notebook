"""Gemini Notebook API の最小クライアント。"""
import requests

from .config import Config

TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = "https://notebook.googleapis.com"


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
