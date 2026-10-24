"""Evidence in Git (BUILD_SPEC section 11). Never writes unmasked data: in MASKING_MODE=none, preview
examples come from a dataset labelled synthetic=true."""
from __future__ import annotations

import datetime as dt
import importlib.metadata as md
import json
import subprocess
from pathlib import Path

from . import compiler
from .profiler import MASKING_DEFERRED_NOTE
from .settings import ROOT

PACKAGES = ("langgraph", "deepagents", "langchain", "langchain-core", "langchain-google-genai", "google-genai", "pydantic",
            "Jinja2", "google-cloud-bigquery", "streamlit")


def versions(models: dict, flags: dict, masking_mode: str) -> dict:
    pk = {}
    for p in PACKAGES:
        try:
            pk[p] = md.version(p)
        except md.PackageNotFoundError:
            pk[p] = None
    return {"packages": pk, "models": models, "flags": flags, "template_hash": compiler.template_hash(),
            "masking_mode": masking_mode,
            "masking_note": MASKING_DEFERRED_NOTE if masking_mode == "none" else None}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def commit_evidence(client_id: str, rule_id: str, *, spec: dict, sql: str, preview: dict, decision: dict,
                    versions_doc: dict, result: dict | None = None, repo: Path = ROOT) -> str:
    """Write evidence/<client_id>/<rule_id>/ and commit it. Returns the commit sha."""
    folder = repo / "evidence" / client_id / rule_id
    folder.mkdir(parents=True, exist_ok=True)
    dump = lambda o: json.dumps(o, indent=2, ensure_ascii=False, sort_keys=True, default=str) + "\n"  # noqa: E731
    (folder / "spec.json").write_text(dump(spec))
    (folder / "query.sql").write_text(sql)
    (folder / "preview.json").write_text(dump(preview))
    (folder / "decision.json").write_text(dump(decision))
    (folder / "versions.json").write_text(dump(versions_doc))
    if result is not None:
        (folder / "result.json").write_text(dump(result))
    rel = str(folder.relative_to(repo))
    _git(repo, "add", "--", rel)
    msg = f"evidence({client_id}): {rule_id} {decision.get('decision', 'approved')} by {decision.get('person', '?')}"
    if _git(repo, "diff", "--cached", "--name-only", "--", rel):
        _git(repo, "commit", "-m", msg, "--", rel)
    return _git(repo, "rev-parse", "HEAD")


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
