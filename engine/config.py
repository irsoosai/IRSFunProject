"""Load versioned parameter files and fingerprint them.

Every run records params_version + params_sha256 so any past result can be
tied to the exact settings that produced it.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARAMS_DIR = ROOT / "params"
_VER_RE = re.compile(r"params_v(\d+)\.(\d+)\.(\d+)\.json$")


def _ver_key(p: Path):
    m = _VER_RE.search(p.name)
    return tuple(int(x) for x in m.groups()) if m else (-1, -1, -1)


def list_versions():
    files = [p for p in PARAMS_DIR.glob("params_v*.json") if _VER_RE.search(p.name)]
    return sorted(files, key=_ver_key)


def canonical_sha256(obj) -> str:
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def load_params(version: str | None = None) -> dict:
    """Load a params file. version=None -> latest."""
    if version is None:
        files = list_versions()
        if not files:
            raise FileNotFoundError(f"no params files in {PARAMS_DIR}")
        path = files[-1]
    else:
        path = PARAMS_DIR / f"params_v{version}.json"
    params = json.loads(path.read_text())
    expected = _VER_RE.search(path.name).groups()
    if params.get("version") != ".".join(expected):
        raise ValueError(f"{path.name}: internal version {params.get('version')} != filename")
    params["_meta"] = {"file": path.name, "sha256": canonical_sha256(params)}
    return params
