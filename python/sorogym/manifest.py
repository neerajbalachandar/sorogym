"""Run manifests (Task 08 Part 1), after the pattern of VarFlExI's
``backends/varflexi/studies/common/run_case.py``: a run identifier, the creation and completion
times (UTC), the command, the run folder, the git commit and whether the tracked files differ
from it (``git status --porcelain --untracked-files=no``), what was run, and a status that goes
from "running" to "completed" or "failed". Written as ``<run folder>/run_manifest.yaml``.
"""

from __future__ import annotations

import datetime as _dt
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import yaml

from sorogym.config import REPOSITORY_ROOT


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def git_state() -> dict[str, Any]:
    """Commit of the repository and whether its tracked files differ from it (VarFlExI's rule)."""

    def _git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPOSITORY_ROOT, capture_output=True, text=True,
                              check=False).stdout.strip()

    commit = _git("rev-parse", "HEAD")
    dirty = bool(_git("status", "--porcelain", "--untracked-files=no"))
    return {"commit": commit or "unknown", "dirty_worktree": dirty}


def new_manifest(run_dir: Path, kind: str, **fields: Any) -> dict[str, Any]:
    """A manifest with the common fields; ``fields`` are added after them."""
    manifest: dict[str, Any] = {
        "run_id": uuid.uuid4().hex,
        "created_utc": utc_now(),
        "kind": kind,
        "command": [sys.executable, *sys.argv],
        "run_dir": str(Path(run_dir)),
        "git": git_state(),
    }
    manifest.update(fields)
    manifest["status"] = "running"
    return manifest


def _plain(value: Any) -> Any:
    """NumPy and Path values as plain YAML values."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if hasattr(value, "item") and callable(value.item):  # NumPy scalar
        return value.item()
    return value


def write_manifest(run_dir: Path, manifest: dict[str, Any]) -> Path:
    path = Path(run_dir) / "run_manifest.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(_plain(manifest), handle, sort_keys=False)
    return path


def finish_manifest(run_dir: Path, manifest: dict[str, Any], status: str = "completed", **fields: Any) -> Path:
    manifest.update(fields)
    manifest["status"] = status
    manifest["completed_utc"] = utc_now()
    return write_manifest(run_dir, manifest)
