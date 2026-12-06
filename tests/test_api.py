from urllib.parse import parse_qs, urlparse

import pytest
import responses

from voice2notebook.api import ApiError, NotebookClient, ReauthRequired, refresh_access_token
from voice2notebook.config import Config

TOKEN_URL = "https://oauth2.googleapis.com/token"
NB_URL = "https://notebook.googleapis.com/v1/notebooks"
CFG = Config(client_id="cid", client_secret="sec", refresh_token="rt", project_id="proj")


def qs(call):
    return parse_qs(urlparse(call.request.url).query)


@responses.activate
def test_refresh_returns_access_token():
    responses.post(TOKEN_URL, json={"access_token": "AT", "expires_in": 3599})
    assert refresh_access_token(CFG) == "AT"
    form = parse_qs(responses.calls[0].request.body)
    assert form == {
        "grant_type": ["refresh_token"],
        "client_id": ["cid"],
        "client_secret": ["sec"],
        "refresh_token": ["rt"],
    }


@responses.activate
def test_refresh_invalid_grant_raises_reauth():
    responses.post(TOKEN_URL, status=400, json={"error": "invalid_grant"})
    with pytest.raises(ReauthRequired):
        refresh_access_token(CFG)


@responses.activate
def test_list_notebooks_sends_headers():
    responses.get(NB_URL, json={"notebooks": [{"name": "notebooks/a", "displayName": "A"}]})
    result = NotebookClient("AT", "proj").list_notebooks()
    assert result == [{"name": "notebooks/a", "displayName": "A"}]
    req = responses.calls[0].request
    assert req.headers["Authorization"] == "Bearer AT"
    assert req.headers["x-goog-user-project"] == "proj"
    assert qs(responses.calls[0])["pageSize"] == ["100"]


@responses.activate
def test_list_notebooks_follows_page_token():
    responses.get(NB_URL, json={"notebooks": [{"name": "notebooks/a"}], "nextPageToken": "t2"})
    responses.get(NB_URL, json={"notebooks": [{"name": "notebooks/b"}, {"name": "notebooks/c"}]})
    result = NotebookClient("AT", "proj").list_notebooks()
    assert [n["name"] for n in result] == ["notebooks/a", "notebooks/b", "notebooks/c"]
    assert "pageToken" not in qs(responses.calls[0])
    assert qs(responses.calls[1])["pageToken"] == ["t2"]


@responses.activate
def test_api_error_message():
    responses.get(NB_URL, status=403, json={"error": {"code": 403, "message": "denied"}})
    with pytest.raises(ApiError) as exc:
        NotebookClient("AT", "proj").list_notebooks()
    assert exc.value.status == 403
    assert exc.value.message == "denied"


# --- Task 3: upload / wait ---
import re  # noqa: E402

from voice2notebook.api import MAX_UPLOAD_BYTES, guess_mime  # noqa: E402

UPLOAD_RE = re.compile(r"https://notebook\.googleapis\.com/upload/v1/notebooks/abc/sources:upload.*")
SOURCE_URL = "https://notebook.googleapis.com/v1/notebooks/abc/sources/s1"


def audio_file(tmp_path, data=b"\x00\x01audio"):
    p = tmp_path / "rec.m4a"
    p.write_bytes(data)
    return p


@responses.activate
def test_upload_sends_raw_bytes_and_mime(tmp_path):
    responses.post(UPLOAD_RE, json={"source": {"name": "notebooks/abc/sources/s1", "state": "PROCESSING"}})
    src = NotebookClient("AT", "proj").upload_source("abc", audio_file(tmp_path), "rec", "audio/mp4")
    assert src["name"] == "notebooks/abc/sources/s1"
    req = responses.calls[0].request
    body = req.body if isinstance(req.body, bytes) else req.body.read()
    assert body == b"\x00\x01audio"
    assert req.headers["Content-Type"] == "audio/mp4"
    assert req.headers["x-goog-user-project"] == "proj"
    assert qs(responses.calls[0])["uploadType"] == ["media"]


@responses.activate
def test_upload_encodes_japanese_display_name(tmp_path):
    responses.post(UPLOAD_RE, json={"source": {"name": "x"}})
    name = "2026-12-06 10:00 定例 & 雑談"
    NotebookClient("AT", "proj").upload_source("abc", audio_file(tmp_path), name, "audio/mp4")
    assert qs(responses.calls[0])["source.displayName"] == [name]


@responses.activate
def test_upload_accepts_prefixed_notebook_id(tmp_path):
    responses.post(UPLOAD_RE, json={"source": {"name": "x"}})
    c = NotebookClient("AT", "proj")
    c.upload_source("abc", audio_file(tmp_path), "n", "audio/mp4")
    c.upload_source("notebooks/abc", audio_file(tmp_path), "n", "audio/mp4")
    path = lambda call: urlparse(call.request.url).path  # noqa: E731
    assert path(responses.calls[0]) == path(responses.calls[1])


@responses.activate
def test_upload_rejects_oversize_file(tmp_path):
    p = tmp_path / "big.m4a"
    with open(p, "wb") as f:
        f.truncate(MAX_UPLOAD_BYTES + 1)
    with pytest.raises(ValueError, match="200"):
        NotebookClient("AT", "proj").upload_source("abc", p, "n", "audio/mp4")
    assert len(responses.calls) == 0


@responses.activate
def test_wait_until_done_returns_on_active():
    responses.get(SOURCE_URL, json={"name": "notebooks/abc/sources/s1", "state": "PROCESSING"})
    responses.get(SOURCE_URL, json={"name": "notebooks/abc/sources/s1", "state": "ACTIVE"})
    slept = []
    src = NotebookClient("AT", "proj").wait_until_done("notebooks/abc/sources/s1", sleep=slept.append)
    assert src["state"] == "ACTIVE"
    assert slept == [10]
    assert len(responses.calls) == 2


@responses.activate
def test_wait_until_done_timeout():
    responses.get(SOURCE_URL, json={"state": "PROCESSING"})
    slept = []
    with pytest.raises(TimeoutError):
        NotebookClient("AT", "proj").wait_until_done(
            "notebooks/abc/sources/s1", interval=1, timeout=2, sleep=slept.append
        )
    assert sum(slept) <= 2


def test_guess_mime(tmp_path):
    from pathlib import Path

    assert guess_mime(Path("a.m4a")) == "audio/mp4"
    assert guess_mime(Path("a.MP3")) == "audio/mpeg"
    assert guess_mime(Path("a.wav")) == "audio/wav"
    with pytest.raises(ValueError):
        guess_mime(Path("a.unknownext"))


@responses.activate
def test_upload_unexpected_response_raises_api_error(tmp_path):
    responses.post(UPLOAD_RE, json={"unexpected": 1})
    with pytest.raises(ApiError, match="unexpected"):
        NotebookClient("AT", "proj").upload_source("abc", audio_file(tmp_path), "n", "audio/mp4")


@responses.activate
def test_create_notebook_posts_display_name():
    import json as _json

    responses.post(NB_URL, json={"name": "notebooks/new1", "displayName": "定例 2026"})
    nb = NotebookClient("AT", "proj").create_notebook("定例 2026")
    assert nb["name"] == "notebooks/new1"
    req = responses.calls[0].request
    assert _json.loads(req.body) == {"display_name": "定例 2026"}
    assert req.headers["x-goog-user-project"] == "proj"
