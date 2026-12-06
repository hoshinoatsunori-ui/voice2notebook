import json

import pytest

from voice2notebook.config import Config, ConfigError, load_config, save_config


def make_config():
    return Config(client_id="cid", client_secret="sec", refresh_token="rt", project_id="proj")


def test_roundtrip(tmp_path):
    path = tmp_path / "voice2notebook-config.json"
    save_config(make_config(), path)
    assert load_config(path) == make_config()


def test_missing_key_raises(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"client_id": "a", "client_secret": "b", "project_id": "p"}), encoding="utf-8")
    with pytest.raises(ConfigError, match="refresh_token"):
        load_config(path)


def test_missing_file_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nope.json")
