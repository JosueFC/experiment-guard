"""Tests for the Upworthy download script; no network is used."""

import hashlib

import pytest
from scripts.download_upworthy import fetch, sha256_of

CONTENT = b"clickability_test_id,impressions,clicks\nabc,100,3\n"
DIGEST = hashlib.sha256(CONTENT).hexdigest()


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.csv"
    path.write_bytes(CONTENT)
    return path


def test_sha256_of_matches_hashlib(source):
    assert sha256_of(source) == DIGEST


def test_fetch_downloads_and_verifies_hash(source, tmp_path):
    dest = tmp_path / "out" / "data.csv"

    fetch(source.as_uri(), dest, DIGEST)

    assert dest.read_bytes() == CONTENT
    assert list(dest.parent.glob("*.part")) == []


def test_fetch_rejects_wrong_hash_and_cleans_up(source, tmp_path):
    dest = tmp_path / "out" / "data.csv"

    with pytest.raises(ValueError, match="SHA-256"):
        fetch(source.as_uri(), dest, "0" * 64)

    assert not dest.exists()
    assert list(dest.parent.glob("*.part")) == []


def test_fetch_skips_download_when_dest_already_valid(tmp_path):
    dest = tmp_path / "out" / "data.csv"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(CONTENT)
    missing_uri = (tmp_path / "missing.csv").as_uri()

    fetch(missing_uri, dest, DIGEST)

    assert dest.read_bytes() == CONTENT
    assert list(dest.parent.glob("*.part")) == []
