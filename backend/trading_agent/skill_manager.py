"""Manages the Trading Agent's SKILL.md file with versioning."""
import os
import difflib
import json
from datetime import datetime, timezone
from pathlib import Path

SKILLS_DIR = Path(__file__).parent / "skills"
SKILL_FILE = SKILLS_DIR / "SKILL.md"
VERSIONS_DIR = SKILLS_DIR / "versions"
VERSIONS_META = VERSIONS_DIR / "versions.json"


def read_skill() -> str:
    """Read the current SKILL.md content."""
    SKILL_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not SKILL_FILE.exists():
        return "# Trading Agent SKILL.md\n\n*(No skills defined yet)*\n"
    return SKILL_FILE.read_text(encoding="utf-8")


def update_skill(new_content: str, reason: str) -> int:
    """
    Write new content to SKILL.md, snapshot current version.
    Returns new version number.
    """
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)

    # Load version history
    meta = _load_meta()
    version = len(meta) + 1

    # Snapshot current content
    current = read_skill()
    snapshot_path = VERSIONS_DIR / f"SKILL_v{version:03d}.md"
    snapshot_path.write_text(current, encoding="utf-8")

    # Record metadata
    meta.append({
        "version": version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        "snapshot_file": snapshot_path.name,
    })
    VERSIONS_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Write new content
    SKILL_FILE.write_text(new_content, encoding="utf-8")
    return version


def get_version(n: int) -> str:
    """Read a specific version snapshot."""
    meta = _load_meta()
    if n < 1 or n > len(meta):
        raise ValueError(f"Version {n} not found. Available: 1-{len(meta)}")
    entry = meta[n - 1]
    snap = VERSIONS_DIR / entry["snapshot_file"]
    return snap.read_text(encoding="utf-8")


def get_diff(v_old: int, v_new: int) -> str:
    """Get unified diff between two versions."""
    old_content = get_version(v_old) if v_old > 0 else ""
    new_content = get_version(v_new) if v_new <= len(list_versions()) else read_skill()
    diff = difflib.unified_diff(
        old_content.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile=f"SKILL_v{v_old:03d}.md",
        tofile=f"SKILL_v{v_new:03d}.md",
    )
    return "".join(diff)


def list_versions() -> list[dict]:
    """Return list of {version, timestamp, reason}."""
    return _load_meta()


def _load_meta() -> list:
    if not VERSIONS_META.exists():
        return []
    try:
        return json.loads(VERSIONS_META.read_text(encoding="utf-8"))
    except Exception:
        return []
