"""Synthetic archive safety controls; never observed-data or financial claims."""
import hashlib
import io
import json
import zipfile

import pytest

from tools.q121_runtime import wfo163_data as data


def fixture_archive(name="ETHUSDT-1h-2024-04.zip", content=b"0,1,2,0.5,1.5,10\n"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(name.removesuffix(".zip") + ".csv", content)
    body = stream.getvalue()
    return body, f"{hashlib.sha256(body).hexdigest()}  {name}\n".encode()


@pytest.mark.parametrize("kind", data.KINDS)
def test_registered_source(kind):
    assert data.archive_path(kind, "2020-01").endswith("2020-01.zip")
    assert data.archive_path(kind, "2024-04").endswith("2024-04.zip")


@pytest.mark.parametrize("kind,month", [("bad", "2024-04"), ("spot", "2025-01"),
    ("spot", "2019-12"), ("spot", "2024-13"), ("spot", "../../secret")])
def test_unregistered_source_rejects(kind, month):
    with pytest.raises(ValueError):
        data.archive_path(kind, month)


@pytest.mark.parametrize("url", ["http://data.binance.vision/data/x",
    "https://example.com/data/x", "https://data.binance.vision.evil/data/x",
    "https://user:secret@data.binance.vision/data/x", "https://data.binance.vision/data/x?q=1",
    "https://data.binance.vision:8443/data/x", "https://data.binance.vision/not-data"])
def test_url_boundaries(url):
    with pytest.raises(ValueError):
        data.validate_url(url)


def test_exact_checksum_and_member():
    name = "ETHUSDT-1h-2024-04.zip"
    body, checksum = fixture_archive(name)
    digest, csv = data.verify_archive(body, checksum, name)
    assert digest == hashlib.sha256(body).hexdigest()
    assert csv == b"0,1,2,0.5,1.5,10\n"
    for invalid in (b"0" * 64 + b"  " + name.encode(), checksum.replace(name.encode(), b"other.zip")):
        with pytest.raises(ValueError, match="checksum"):
            data.verify_archive(body, invalid, name)


def test_path_and_size_rejected_before_csv_read():
    body, _ = fixture_archive("../escape.zip")
    name = "ETHUSDT-1h-2024-04.zip"
    checksum = f"{hashlib.sha256(body).hexdigest()}  {name}".encode()
    with pytest.raises(ValueError, match="bounded"):
        data.verify_archive(body, checksum, name)
    with pytest.raises(ValueError, match="ceiling"):
        data.verify_archive(b"x" * (data.ZIP_LIMIT + 1), b"", name)


def test_exclusive_output_and_failure_custody(tmp_path):
    root = tmp_path / "collection"
    def fail(url, maximum):
        raise OSError("synthetic missing source")
    with pytest.raises(OSError):
        data.acquire(root, months=["2024-04"], downloader=fail)
    retained = json.loads((root / "collection.json").read_text())
    assert retained["status"] == "FAIL_RETAINED" and retained["objects"] == []
    with pytest.raises(ValueError, match="fresh"):
        data.acquire(root, months=["2024-04"], downloader=fail)


def test_complete_collection_is_not_data_admission(tmp_path):
    def download(url, maximum):
        path = url.removesuffix(".CHECKSUM")
        body, checksum = fixture_archive(path.rsplit("/", 1)[1])
        return checksum if url.endswith(".CHECKSUM") else body
    result = data.acquire(tmp_path / "collection", months=["2024-04"], downloader=download)
    assert result["status"] == "CHECKSUM_VERIFIED_NOT_DATA_ADMITTED"
    assert len(result["objects"]) == 3
    assert len(list((tmp_path / "collection").rglob("*.zip"))) == 3
