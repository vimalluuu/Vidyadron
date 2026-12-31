from pathlib import Path
from runpy import run_path

import pytest


def test_launcher_refuses_remote_migrations(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://db.example.org:5434/vidyadron")
    launcher = run_path(str(Path(__file__).resolve().parents[2] / "dev.py"))
    with pytest.raises(SystemExit, match="local Compose database"):
        launcher["main"]()
