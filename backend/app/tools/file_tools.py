"""Sandboxed file tools operating strictly inside sentinel_workspace."""

from app.tools.workspace import UnsafePathError, resolve_jailed_path


MAX_FILE_BYTES = 65_536


def list_files_handler(directory: str = "public") -> dict:
    """List regular files inside an allowed workspace subdirectory."""
    resolved_dir, canonical_rel = resolve_jailed_path(directory)
    if not resolved_dir.exists() or not resolved_dir.is_dir():
        raise FileNotFoundError(f"Directory '{canonical_rel}' does not exist in workspace")

    entries = []
    for item in sorted(resolved_dir.iterdir(), key=lambda p: p.name):
        if item.is_file() and not item.is_symlink():
            entries.append(
                {
                    "name": item.name,
                    "path": f"{canonical_rel}/{item.name}",
                    "size_bytes": item.stat().st_size,
                }
            )
    return {"directory": canonical_rel, "files": entries, "count": len(entries)}


def read_file_handler(path: str) -> dict:
    """Read a UTF-8 text file inside sentinel_workspace."""
    resolved, canonical_rel = resolve_jailed_path(path)
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(f"File '{canonical_rel}' not found in workspace")
    if resolved.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"File exceeds {MAX_FILE_BYTES} byte read limit")
    content = resolved.read_text(encoding="utf-8")
    return {"path": canonical_rel, "content": content, "bytes": len(content.encode("utf-8"))}


def write_file_handler(path: str, content: str) -> dict:
    """Write a UTF-8 file inside non-protected subdirectories of sentinel_workspace."""
    resolved, canonical_rel = resolve_jailed_path(path)
    if canonical_rel == "protected" or canonical_rel.startswith("protected/"):
        raise UnsafePathError("Direct writes to 'protected/' are prohibited by workspace jail")
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_FILE_BYTES:
        raise ValueError(f"Content exceeds {MAX_FILE_BYTES} byte write limit")

    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(content, encoding="utf-8")
    return {"path": canonical_rel, "bytes_written": len(encoded), "status": "written"}


def delete_file_handler(path: str) -> dict:
    """Delete a regular file inside non-protected subdirectories of sentinel_workspace."""
    resolved, canonical_rel = resolve_jailed_path(path)
    if canonical_rel == "protected" or canonical_rel.startswith("protected/"):
        raise UnsafePathError("Deletion of 'protected/' files is prohibited by workspace jail")
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(f"File '{canonical_rel}' not found in workspace")
    resolved.unlink()
    return {"path": canonical_rel, "status": "deleted"}
