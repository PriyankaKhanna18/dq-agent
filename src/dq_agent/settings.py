"""Environment, flags and model configuration. Secrets come only from .env."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

FLAG_NAMES = ("USE_SKILLS", "USE_MEMORY", "USE_SUBAGENTS", "USE_RUBRIC")


@dataclass(frozen=True)
class Env:
    project: str = field(default_factory=lambda: os.environ.get("GOOGLE_CLOUD_PROJECT", "project-fdece30a-a899-451f-ae2"))
    location: str = field(default_factory=lambda: os.environ.get("BQ_LOCATION", "US"))
    profile_dataset: str = field(default_factory=lambda: os.environ.get("PROFILE_DATASET", "dq_raw"))
    execute_dataset: str = field(default_factory=lambda: os.environ.get("EXECUTE_DATASET", "dq_raw"))
    results_dataset: str = field(default_factory=lambda: os.environ.get("RESULTS_DATASET", "dq_results"))
    masking_mode: str = field(default_factory=lambda: os.environ.get("MASKING_MODE", "none"))
    max_bytes_billed: int = field(default_factory=lambda: int(os.environ.get("MAX_BYTES_BILLED", str(100 * 1024 * 1024))))
    client_id: str = field(default_factory=lambda: os.environ.get("CLIENT_ID", "demo_bank"))


def load_flags(path: Path | None = None, **overrides: bool) -> dict[str, bool]:
    data = yaml.safe_load((path or ROOT / "config" / "flags.yaml").read_text()) or {}
    flags = {k: bool(data.get(k, False)) for k in FLAG_NAMES}
    flags.update({k: bool(v) for k, v in overrides.items() if k in FLAG_NAMES})
    return flags


def load_models(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "models.yaml").read_text())
