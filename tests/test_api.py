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
