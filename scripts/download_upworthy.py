"""Download the exploratory split of the Upworthy Research Archive (CC BY 4.0)."""

import hashlib
import urllib.request
from pathlib import Path

URL = "https://osf.io/download/3vqmp/"
# Published by OSF for this file; recorded 2026-12-23.
SHA256 = "8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce"
DEST = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "raw"
    / "upworthy-archive-exploratory-packages-03.12.2020.csv"
)
CHUNK_SIZE = 1024 * 1024
TIMEOUT_SECONDS = 60


def sha256_of(path: Path) -> str:
    """Return the lowercase hex SHA-256 digest of ``path``."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(url: str, dest: Path, expected_sha256: str) -> None:
    """Download ``url`` to ``dest`` unless ``dest`` already matches the hash.

    Writes to a sibling ``.part`` file first, deletes it on any failure or
    SHA-256 mismatch, and replaces ``dest`` only after verification succeeds.
    """
    if dest.exists() and sha256_of(dest) == expected_sha256:
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(f"{dest.name}.part")
    try:
        with (
            urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response,
            part.open("wb") as out,
        ):
            while chunk := response.read(CHUNK_SIZE):
                out.write(chunk)
        actual = sha256_of(part)
        if actual != expected_sha256:
            raise ValueError(
                f"SHA-256 mismatch for {dest.name}: "
                f"expected {expected_sha256}, got {actual}"
            )
        part.replace(dest)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def main() -> None:
    fetch(URL, DEST, SHA256)
    print(f"Verified: {DEST}")


if __name__ == "__main__":
    main()
