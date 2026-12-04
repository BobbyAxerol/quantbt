"""Retained-only Stage 2 source loader; no downloader or availability inference."""
from hashlib import sha256
import json
from pathlib import Path

from .spot164_facts import load_market, START, DAY
from .stage2164_venue import DailyBar, DailyMarket, EXIT

BODY_SHA = "4c93fa5d3c85af64ee597aee08ddd61643f99a66bc36dccfe97be84bf1a5ab4a"
FOLDER = Path(".maturin/q121-16-4/attempt-001/collection-02")


def daily_rows(payload):
    if type(payload) is not dict or payload.get("code") != "0" or type(payload.get("data")) is not list:
        raise ValueError("successful retained OKX data envelope required")
    selected = {}
    for ordinal, row in enumerate(payload["data"]):
        if type(row) is not list or len(row) != 9 or not all(type(v) is str for v in row):
            raise ValueError("exact nine-field decimal source row required")
        if not row[0].isascii() or not row[0].isdigit():
            raise ValueError("integer source timestamp required")
        at = int(row[0])*1_000_000
        if START-DAY <= at <= EXIT:
            if at in selected or row[8] != "1":
                raise ValueError("duplicate or unconfirmed selected daily row")
            digest = sha256(json.dumps(row,separators=(",", ":")).encode()).hexdigest()
            selected[at] = DailyBar(at,row[1],row[4],ordinal,digest)
    return tuple(selected[at] for at in sorted(selected))


def load_sources(root):
    root = Path(root)
    folder = root/FOLDER
    body, receipt_path, catalog_path = (folder/name for name in
        ("okx-daily-08.body", "okx-daily-08.json", "collection.json"))
    for path in (body,receipt_path,catalog_path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("retained regular source files required")
    if body.stat().st_size > 65536:
        raise ValueError("bounded source body required")
    raw = body.read_bytes()
    receipt = json.loads(receipt_path.read_bytes())
    catalog = json.loads(catalog_path.read_bytes())
    if (sha256(raw).hexdigest()!=BODY_SHA or receipt.get("body_sha256")!=BODY_SHA
        or receipt.get("status")!="COMPLETE" or receipt.get("http_status")!=200
        or receipt.get("body_bytes")!=len(raw) or receipt.get("historical_available_at") is not None
        or [r for r in catalog["objects"] if r.get("id")=="okx-daily-08"] != [receipt]):
        raise ValueError("retained body/receipt/catalog custody mismatch")
    pins = tuple((str(path.relative_to(root)),sha256(path.read_bytes()).hexdigest())
                 for path in (body,receipt_path,catalog_path))
    daily = DailyMarket(daily_rows(json.loads(raw)),pins)
    return load_market(root),daily
