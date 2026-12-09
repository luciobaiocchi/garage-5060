"""Validate a model artifact against its pinned manifest entry."""
import hashlib
from pathlib import Path


def verify(path: Path, expected_sha256: str, expected_bytes: int | None = None) -> None:
    if expected_bytes is not None and path.stat().st_size != expected_bytes:
        raise ValueError(f"Unexpected size for {path}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_sha256:
            raise ValueError(f"SHA-256 mismatch for {path}")
