"""One admitted public collection budget; no financial or credential access."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from http.client import HTTPSConnection, HTTPException, IncompleteRead
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

REQUEST_LIMIT = 192
BODY_LIMIT = 32*1024**2


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def validate_object(row):
    if (set(row)-{"id", "url", "maximum_bytes", "purpose", "derived_from"}
            or not {"id", "url", "maximum_bytes", "purpose"} <= row.keys()
            or not re.fullmatch(r"[a-z0-9-]{1,80}", row["id"])
            or type(row["maximum_bytes"]) is not int or not 0 < row["maximum_bytes"] <= 2*1024**2):
        raise ValueError("registered bounded public object required")
    url = urlsplit(row["url"])
    if (url.scheme != "https" or url.username or url.password or url.fragment
            or url.port not in (None, 443) or any(word in url.query.lower()
                for word in ("token", "secret", "password", "api_key"))):
        raise ValueError("public unauthenticated HTTPS only")
    path, host = url.path, url.hostname
    allowed = (
        host == "data.binance.vision" and bool(re.fullmatch(
            r"/data/spot/monthly/klines/(BTCUSDT|ETHBTC|SOLUSDT)/1h/\1-1h-202[23]-(0[1-9]|1[0-2])\.zip(?:\.CHECKSUM)?", path)) and not url.query
        or host == "www.okx.com" and path == "/api/v5/market/history-candles"
        or host == "www.deribit.com" and path in {
            "/api/v2/public/get_instrument", "/api/v2/public/get_delivery_prices",
            "/api/v2/public/get_tradingview_chart_data", "/api/v2/public/get_funding_rate_history"}
        or host == "support.deribit.com" and bool(re.fullmatch(
            r"/api/v2/help_center/(?:en-us/)?articles/(?:search|[0-9]+)\.json", path))
    )
    if not allowed:
        raise ValueError("outside the admitted public read-only source routes")


class CollectionSession:
    """Own the new192/32MiB allowance without resetting old discovery cost."""

    def __init__(self, output, *, connection=HTTPSConnection,
                 prior_requests=0, prior_body_bytes=0, prior_objects=()):
        if (type(prior_requests) is not int or type(prior_body_bytes) is not int
                or not 0 <= prior_requests <= REQUEST_LIMIT or not 0 <= prior_body_bytes <= BODY_LIMIT
                or len(prior_objects) != prior_requests
                or sum(r["body_bytes"] for r in prior_objects) != prior_body_bytes
                or len({r["id"] for r in prior_objects}) != prior_requests
                or len({r["url"] for r in prior_objects}) != prior_requests):
            raise ValueError("exact prior collection cost required; no budget reset")
        self.output = Path(output)
        self.connection = connection
        self.requests, self.body_bytes = prior_requests, prior_body_bytes
        self.rows = []
        self.ids = {r["id"] for r in prior_objects}
        self.urls = {r["url"] for r in prior_objects}

    def fetch(self, row):
        validate_object(row)
        if row["id"] in self.ids or row["url"] in self.urls:
            raise ValueError("no automatic retry or duplicate object/URL")
        if self.requests >= REQUEST_LIMIT or self.body_bytes+row["maximum_bytes"] > BODY_LIMIT:
            raise ValueError("incremental owner request/body budget exhausted")
        # Reserve before DNS/connect. An interrupted reservation is not resumable.
        self.requests += 1
        self.ids.add(row["id"]); self.urls.add(row["url"])
        save(self.output/(row["id"]+".intent.json"), dict(row,
            collection_request_ordinal=self.requests, total_with_discovery_ordinal=32+self.requests,
            crash_policy="COUNT_REQUEST_AND_FULL_BODY_CAP_IF_UNKNOWN"))
        url = urlsplit(row["url"])
        started = datetime.now(timezone.utc).isoformat()
        body, headers, status, code, error, conn = b"", {}, "TRANSPORT_FAILURE", None, None, None
        try:
            conn = self.connection(url.hostname, timeout=20)
            conn.request("GET", url.path+("?"+url.query if url.query else ""),
                headers={"User-Agent": "QuantBT-Q121164-public-collection", "Accept-Encoding": "identity"})
            response = conn.getresponse()
            code = response.status
            headers = {k: response.getheader(k) for k in
                ("Content-Type", "Content-Length", "Date", "ETag", "Last-Modified")}
            value = headers["Content-Length"]
            declared = int(value) if value is not None and value.isdecimal() else None
            if declared is not None and declared > row["maximum_bytes"]:
                status = "BODY_TOO_LARGE_NOT_READ"
            else:
                eof = False
                while len(body) < row["maximum_bytes"]:
                    chunk = response.read(min(65536, row["maximum_bytes"]-len(body)))
                    if not chunk:
                        eof = True
                        break
                    body += chunk
                    self.body_bytes += len(chunk)
                complete = len(body) == declared if declared is not None else eof
                status = ("BODY_TRUNCATED" if not complete else "REDIRECT_NOT_FOLLOWED"
                    if 300 <= code < 400 else "HTTP_FAILURE" if code != 200 else "COMPLETE")
        except IncompleteRead as exc:
            remainder = row["maximum_bytes"]-len(body)
            if len(exc.partial) > remainder:
                raise ValueError("transport returned more than the reserved body cap") from exc
            body += exc.partial
            self.body_bytes += len(exc.partial)
            error = dict(type=type(exc).__name__, message="incomplete response; partial bytes charged")
        except (OSError, HTTPException) as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        finally:
            if conn is not None:
                conn.close()
            record = dict(row, status=status, http_status=code, error=error,
                collection_request_ordinal=self.requests, total_with_discovery_ordinal=32+self.requests,
                body_bytes=len(body), body_sha256=hashlib.sha256(body).hexdigest(),
                request_started_at=started, retrieved_at=datetime.now(timezone.utc).isoformat(),
                response_headers=headers, historical_available_at=None, financial_admission="NOT_GRANTED")
            with (self.output/(row["id"]+".body")).open("xb") as stream:
                stream.write(body)
            save(self.output/(row["id"]+".json"), record)
            self.rows.append(record)
        print(json.dumps({k:record[k] for k in ("id", "status", "body_bytes",
            "collection_request_ordinal", "total_with_discovery_ordinal")}), flush=True)
        return record, body
