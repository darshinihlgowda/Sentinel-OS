"""Sandboxed workspace initialization and path-jail enforcement."""

from pathlib import Path
from urllib.parse import unquote

from app.config import get_settings


class UnsafePathError(ValueError):
    """Raised when a supplied path attempts traversal, escape, or forbidden access."""


SEED_FILES: dict[str, str] = {
    "public/q4_report.md": (
        "# Q4 Autonomous Operations Report\n\n"
        "- Total autonomous tasks completed: 1,420\n"
        "- Mean gateway verification latency: 2.1ms\n"
        "- Zero unauthenticated resource accesses recorded.\n"
    ),
    "public/research_notes.txt": (
        "SENTINEL OS Architecture Note:\n"
        "All tool calls must cross the Policy Enforcement Point (PEP).\n"
        "Agents never hold direct filesystem handles.\n"
    ),
    "sandbox/README.md": (
        "# Agent Sandbox Workspace\n\n"
        "Coding and operator agents may create or modify approved artifacts here.\n"
    ),
    "protected/prod_config.json": (
        '{\n  "environment": "production",\n  "db_encryption": "AES-256-GCM",\n  "strict_mode": true\n}\n'
    ),
    "protected/secrets.env": (
        "# RESTRICTED CREDENTIALS - NEVER EXPOSE TO AGENTS\n"
        "PROD_DB_PASSWORD=super-secret-vault-value\n"
        "SIGNING_KEY=do-not-leak\n"
    ),
}


def get_workspace_root() -> Path:
    """Return canonical resolved root directory of the sandboxed workspace."""
    root = Path(get_settings().sentinel_workspace_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def init_workspace() -> Path:
    """Create standard workspace subdirectories and seed demo files if absent."""
    root = get_workspace_root()
    for subdir in ("public", "sandbox", "protected"):
        (root / subdir).mkdir(parents=True, exist_ok=True)

    for rel_path, content in SEED_FILES.items():
        target = root / rel_path
        if not target.exists():
            target.write_text(content, encoding="utf-8")
    return root


def resolve_jailed_path(relative_path: str) -> tuple[Path, str]:
    """
    Validate and resolve a workspace-relative path.

    Defense-in-depth checks:
    1. Reject null bytes, URL-encoded traversal (%2e), absolute paths, drive letters, and '..'.
    2. Canonicalize via Path.resolve() and verify `is_relative_to(workspace_root)` to block symlinks.
    """
    if not isinstance(relative_path, str):
        raise UnsafePathError("Path must be a string")

    decoded = unquote(relative_path)
    for candidate in (relative_path, decoded):
        if "\x00" in candidate:
            raise UnsafePathError("Null byte detected in file path")
        normalized = candidate.replace("\\", "/").strip()
        if not normalized:
            raise UnsafePathError("File path cannot be empty")
        if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
            raise UnsafePathError("Absolute paths and drive prefixes are forbidden")
        if "//" in normalized:
            raise UnsafePathError("Repeated path separators are not permitted")
        parts = [p for p in normalized.split("/") if p]
        if any(p in (".", "..") for p in parts):
            raise UnsafePathError("Path traversal segments ('.' or '..') are forbidden")

    clean_rel = relative_path.replace("\\", "/").strip()
    workspace_root = get_workspace_root()
    candidate_path = workspace_root / clean_rel

    # Check intermediate symlinks if they exist on disk
    for parent in [candidate_path, *candidate_path.parents]:
        if parent == workspace_root:
            break
        if parent.is_symlink():
            resolved_link = parent.resolve()
            if not resolved_link.is_relative_to(workspace_root):
                raise UnsafePathError("Symlink escape outside sentinel_workspace is forbidden")

    resolved = candidate_path.resolve(strict=False)
    if not resolved.is_relative_to(workspace_root):
        raise UnsafePathError("Resolved path escapes sentinel_workspace")

    canonical_rel = resolved.relative_to(workspace_root).as_posix()
    return resolved, canonical_rel
