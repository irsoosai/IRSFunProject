"""Run logs: one JSON per run, never overwritten.

Contains the full params dict, its sha256, the sha256 of every data file used,
the code commit, and the outputs, so any past week can be reproduced exactly:
  git checkout <code_commit> && python -m engine.run --params <version> --asof <asof>
"""
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT

RUNS = ROOT / "runs"


def _git_commit() -> str:
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def write_run(kind: str, asof: str, params: dict, data_fp: dict, outputs: dict,
              runs_dir: Path = RUNS) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    ver = params["version"]
    path = runs_dir / f"{asof}_v{ver}_{kind}.json"
    n = 1
    while path.exists():
        n += 1
        path = runs_dir / f"{asof}_v{ver}_{kind}_{n}.json"
    rec = {
        "kind": kind,
        "asof": asof,
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_commit": _git_commit(),
        "params_version": ver,
        "params_sha256": params["_meta"]["sha256"],
        "params": {k: v for k, v in params.items() if k != "_meta"},
        "data_sha256": data_fp,
        "outputs": outputs,
    }
    path.write_text(json.dumps(rec, indent=2, default=str))
    return path
