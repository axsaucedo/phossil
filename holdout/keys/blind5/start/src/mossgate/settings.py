"""What config.toml says."""
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load():
    return tomllib.loads((ROOT / "config.toml").read_text())


def db_path():
    return ROOT / load()["db"]


def text(name):
    return (ROOT / "texts" / f"{name}.txt").read_text()
