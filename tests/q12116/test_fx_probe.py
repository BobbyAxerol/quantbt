"""No HTTP/native/account calls: literal F0 route and unit controls."""
import json
import hashlib
from pathlib import Path
import time

import pytest

from tools.q121_runtime.fx166_probe import candles, product, validate_url, PRODUCT, DOC
from tools.q121_runtime import fx166_probe as probe


@pytest.mark.parametrize("url", [PRODUCT, DOC, PRODUCT + "/candles?granularity=3600"
    "&start=2021-12-31T22:00:00Z&end=2022-01-01T02:00:00Z"])
def test_registered_routes(url):
    validate_url(url)


@pytest.mark.parametrize("url", ["http://api.exchange.coinbase.com/products/USDT-USD",
    "https://api.exchange.coinbase.com/orders", PRODUCT + "?api_key=secret",
    "https://evil.test/products/USDT-USD", PRODUCT.replace("USDT-USD", "USDT-USDC"),
    "https://user:password@api.exchange.coinbase.com/products/USDT-USD",
    PRODUCT + "/candles?granularity=86400&start=2022-01-01&end=2024-01-01"])
def test_forbidden_routes(url):
    with pytest.raises(ValueError):
        validate_url(url)


def test_product_quote_direction():
    row = {"id": "USDT-USD", "base_currency": "USDT", "quote_currency": "USD"}
    assert product(json.dumps(row))["quote_currency"] == "USD"
    row["base_currency"] = "USD"
    with pytest.raises(ValueError):
        product(json.dumps(row))


def test_exact_decimal_candles():
    assert candles(b'[[1640995200,0.98,1.02,1.01,1.000001,12]]') == [
        {"start_seconds": 1640995200, "close_usd_per_usdt": "1.000001"}]


@pytest.mark.parametrize("raw", [b'[]', b'[[1,1,2,1,1,1]]',
    b'[[1640995200,1,2,1,0,1]]', b'[[1640995200,1,2,1,NaN,1]]',
    b'[[1640995200,1,2,1,1,1],[1640995200,1,2,1,1,1]]'])
def test_invalid_candles(raw):
    with pytest.raises(ValueError):
        candles(raw)


def register(tmp_path, monkeypatch):
    monkeypatch.setattr(probe, "resources", lambda output, **kwargs: {})
    probe.save(tmp_path / "registration.json", {
        "deadline_epoch": time.time() + 60,
        "source_sha256": hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()})


def test_failed_request_is_durably_spent(tmp_path, monkeypatch):
    register(tmp_path, monkeypatch)

    def failed(*args, **kwargs):
        assert (tmp_path / "one.intent.json").exists()
        raise OSError("synthetic transport failure")

    record = probe.fetch(tmp_path, "one", PRODUCT, 1024, connection=failed)
    assert record["status"] == "TRANSPORT_FAILURE"
    assert json.loads((tmp_path / "one.response.json").read_bytes())["ordinal"] == 1
    with pytest.raises(ValueError, match="no retry"):
        probe.fetch(tmp_path, "two", PRODUCT, 1024, connection=failed)


def test_budget_and_deadline_precede_connection(tmp_path, monkeypatch):
    register(tmp_path, monkeypatch)
    for i in range(8):
        probe.save(tmp_path / f"spent-{i}.intent.json", {"url": str(i), "reserved_body_bytes": 1})
    with pytest.raises(ValueError, match="exhausted"):
        probe.fetch(tmp_path, "new", PRODUCT, 1024, connection=lambda *_: pytest.fail("HTTP"))


def test_redirect_is_retained_not_followed(tmp_path, monkeypatch):
    register(tmp_path, monkeypatch)

    class Redirect:
        status = 301

        def getheader(self, key):
            return {"Location": "https://evil.test/", "Content-Length": "0"}.get(key)

        def read(self, size):
            pytest.fail("redirect body must not be read")

    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, method, path, headers):
            assert method == "GET" and "Authorization" not in headers

        def getresponse(self):
            return Redirect()

        def close(self):
            pass

    record = probe.fetch(tmp_path, "redirect", PRODUCT, 1024, connection=Connection)
    assert record["status"] == "REDIRECT_NOT_FOLLOWED"
    assert record["automatic_redirects"] == 0
    assert (tmp_path / "redirect.body").read_bytes() == b""


@pytest.mark.parametrize("reason", ["deadline", "closed", "source", "bytes"])
def test_no_capture_after_exhaustion_or_source_mutation(tmp_path, monkeypatch, reason):
    register(tmp_path, monkeypatch)
    entry = json.loads((tmp_path / "registration.json").read_bytes())
    if reason == "deadline":
        entry["deadline_epoch"] = time.time() - 1
    elif reason == "closed":
        probe.save(tmp_path / "result.json", {"status": "CLOSED"})
    elif reason == "source":
        entry["source_sha256"] = "wrong"
    else:
        probe.save(tmp_path / "spent.intent.json", {"url": "other", "reserved_body_bytes": 2 * 1024**2})
    (tmp_path / "registration.json").unlink()
    probe.save(tmp_path / "registration.json", entry)
    with pytest.raises(ValueError):
        probe.fetch(tmp_path, "blocked", PRODUCT, 1024,
                    connection=lambda *_: pytest.fail("connection must not open"))
