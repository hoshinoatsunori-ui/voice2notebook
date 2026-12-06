"""設定ファイル voice2notebook-config.json の読み書き。"""
import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    client_id: str
    client_secret: str
    refresh_token: str
    project_id: str


def load_config(path: Path) -> Config:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"設定ファイルが見つかりません: {path}")
    except json.JSONDecodeError as e:
        raise ConfigError(f"設定ファイルが JSON として読めません: {path} ({e})")
    missing = [f.name for f in fields(Config) if not data.get(f.name)]
    if missing:
        raise ConfigError(f"設定ファイルに項目がありません: {', '.join(missing)}")
    return Config(**{f.name: data[f.name] for f in fields(Config)})


def save_config(config: Config, path: Path) -> None:
    Path(path).write_text(json.dumps(asdict(config), indent=2, ensure_ascii=False), encoding="utf-8")
