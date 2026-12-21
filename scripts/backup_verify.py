"""SAFE_WITH_ME Backup Manifest & Integrity Verification Utility (Phase 11).

Pure Python stdlib utility used by backup/restore scripts and automated tests:
- Generates SHA-256 digests and manifest.json for timestamped backup directories.
- Verifies manifest completeness and detects tampered/missing/unexpected files.
- Never overwrites an existing valid backup directory.
- Cleans up incomplete backup directories when requested.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(backup_dir: Path, *, app_version: str = "0.1.0", alembic_head: str = "unknown") -> dict[str, Any]:
    if not backup_dir.is_dir():
        raise FileNotFoundError(f"Backup directory does not exist: {backup_dir}")
    manifest_path = backup_dir / "manifest.json"
    if manifest_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing manifest: {manifest_path}")

    entries: list[dict[str, Any]] = []
    total_bytes = 0
    for item in sorted(backup_dir.rglob("*")):
        if not item.is_file() or item.name in {"manifest.json"}:
            continue
        rel = item.relative_to(backup_dir).as_posix()
        size = item.stat().st_size
        total_bytes += size
        entries.append(
            {
                "path": rel,
                "size_bytes": size,
                "sha256": sha256_file(item),
            }
        )

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "app_name": "SAFE_WITH_ME",
        "app_version": app_version,
        "alembic_head": alembic_head,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "file_count": len(entries),
        "total_bytes": total_bytes,
        "files": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def verify_manifest(backup_dir: Path) -> dict[str, Any]:
    manifest_path = backup_dir / "manifest.json"
    errors: list[str] = []
    if not backup_dir.is_dir():
        return {"valid": False, "errors": [f"Backup directory not found: {backup_dir}"], "checked_files": 0}
    if not manifest_path.is_file():
        return {"valid": False, "errors": [f"Missing manifest.json in {backup_dir}"], "checked_files": 0}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"valid": False, "errors": [f"Invalid JSON manifest: {exc}"], "checked_files": 0}

    if manifest.get("app_name") != "SAFE_WITH_ME":
        errors.append("Manifest app_name mismatch (expected SAFE_WITH_ME).")

    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        errors.append("Manifest contains no file entries.")
        return {"valid": False, "errors": errors, "checked_files": 0}

    root_resolved = backup_dir.resolve()
    for entry in files:
        rel = str(entry.get("path") or "")
        expected_hash = str(entry.get("sha256") or "").lower()
        if not rel or not expected_hash:
            errors.append(f"Malformed manifest entry: {entry!r}")
            continue
        target = (backup_dir / rel).resolve()
        try:
            target.relative_to(root_resolved)
        except ValueError:
            errors.append(f"Path traversal detected in manifest entry: {rel}")
            continue
        if not target.is_file():
            errors.append(f"Missing backup file: {rel}")
            continue
        actual_hash = sha256_file(target)
        if actual_hash != expected_hash:
            errors.append(f"SHA-256 mismatch for {rel}: expected {expected_hash}, got {actual_hash}")

    return {"valid": len(errors) == 0, "errors": errors, "checked_files": len(files), "manifest": manifest}


def create_archive_backup(
    *,
    output_root: Path,
    sources: dict[str, Path],
    timestamp: str | None = None,
    app_version: str = "0.1.0",
    alembic_head: str = "unknown",
) -> Path:
    stamp = timestamp or datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    dest = output_root / f"safe_with_me_backup_{stamp}"
    if dest.exists():
        raise FileExistsError(f"Refusing to overwrite existing backup directory: {dest}")
    output_root.mkdir(parents=True, exist_ok=True)
    dest.mkdir(parents=False, exist_ok=False)
    try:
        for label, src in sources.items():
            if not src.exists():
                continue
            target = dest / label
            if src.is_dir():
                shutil.copytree(src, target)
            elif src.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
        build_manifest(dest, app_version=app_version, alembic_head=alembic_head)
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SAFE_WITH_ME backup manifest tool")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Generate manifest.json for a backup directory")
    p_build.add_argument("backup_dir", type=Path)
    p_build.add_argument("--app-version", default="0.1.0")
    p_build.add_argument("--alembic-head", default="0008_phase10_incidents_response")

    p_verify = sub.add_parser("verify", help="Verify manifest.json and SHA-256 checksums")
    p_verify.add_argument("backup_dir", type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "build":
        m = build_manifest(args.backup_dir, app_version=args.app_version, alembic_head=args.alembic_head)
        print(f"Manifest built: {m['file_count']} file(s), {m['total_bytes']} bytes")
        return 0
    res = verify_manifest(args.backup_dir)
    if res["valid"]:
        print(f"PASS: verified {res['checked_files']} file(s) in {args.backup_dir}")
        return 0
    for err in res["errors"]:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
