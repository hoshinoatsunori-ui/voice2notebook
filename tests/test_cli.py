import pytest

from voice2notebook import cli
from voice2notebook.api import ReauthRequired
from voice2notebook.config import Config, save_config


class FakeClient:
    instances = []
    wait_result = {"state": "ACTIVE"}

    def __init__(self, access_token, project_id, session=None):
        self.uploads = []
        FakeClient.instances.append(self)

    def list_notebooks(self):
        return [{"name": "notebooks/a", "displayName": "会議A"}, {"name": "notebooks/b", "displayName": "B"}]

    def upload_source(self, notebook_id, path, display_name, mime):
        self.uploads.append((notebook_id, path, display_name, mime))
        return {"name": "notebooks/a/sources/s1", "state": "PROCESSING"}

    def create_notebook(self, display_name):
        return {"name": "notebooks/new1", "displayName": display_name}

    def wait_until_done(self, source_name, **kw):
        self.wait_kwargs = kw
        return FakeClient.wait_result


@pytest.fixture
def env(tmp_path, monkeypatch):
    cfg = tmp_path / "voice2notebook-config.json"
    save_config(Config("cid", "sec", "rt", "proj"), cfg)
    FakeClient.instances = []
    FakeClient.wait_result = {"state": "ACTIVE"}
    monkeypatch.setattr(cli, "NotebookClient", FakeClient)
    monkeypatch.setattr(cli, "refresh_access_token", lambda config: "AT")
    audio = tmp_path / "rec.m4a"
    audio.write_bytes(b"x")
    return cfg, audio


def test_list_command_prints_notebooks(env, capsys):
    cfg, _ = env
    assert cli.main(["list", "--config", str(cfg)]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines == ["会議A\tnotebooks/a", "B\tnotebooks/b"]


def test_upload_command_exit_code_on_failed(env, capsys):
    cfg, audio = env
    FakeClient.wait_result = {"state": "FAILED"}
    assert cli.main(["upload", str(audio), "--notebook", "a", "--config", str(cfg)]) == 1
    assert "FAILED" in capsys.readouterr().out


def test_upload_command_passes_mime_override(env):
    cfg, audio = env
    assert cli.main(["upload", str(audio), "--notebook", "a", "--mime", "audio/x-m4a", "--config", str(cfg)]) == 0
    assert FakeClient.instances[0].uploads == [("a", audio, "rec", "audio/x-m4a")]


def test_reauth_exit_code(env, monkeypatch, capsys):
    cfg, _ = env

    def boom(config):
        raise ReauthRequired("expired")

    monkeypatch.setattr(cli, "refresh_access_token", boom)
    assert cli.main(["list", "--config", str(cfg)]) == 2
    assert "auth" in capsys.readouterr().out


def test_upload_command_prints_source_on_failed(env, capsys):
    cfg, audio = env
    FakeClient.wait_result = {"state": "FAILED", "error": {"message": "audio too long"}}
    assert cli.main(["upload", str(audio), "--notebook", "a", "--config", str(cfg)]) == 1
    assert "audio too long" in capsys.readouterr().out


def test_upload_command_passes_timeout(env):
    cfg, audio = env
    assert cli.main(["upload", str(audio), "--notebook", "a", "--timeout", "7200", "--config", str(cfg)]) == 0
    assert FakeClient.instances[0].wait_kwargs["timeout"] == 7200


def test_create_command_prints_new_notebook(env, capsys):
    cfg, _ = env
    assert cli.main(["create", "新しい会議", "--config", str(cfg)]) == 0
    assert "新しい会議	notebooks/new1" in capsys.readouterr().out
