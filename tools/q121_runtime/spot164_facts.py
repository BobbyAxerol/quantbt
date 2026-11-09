"""Bounded immutable spot sources and prefix-only views; never execution."""
from dataclasses import asdict, dataclass
from decimal import Decimal
import csv
import hashlib
import io
import json
from pathlib import Path
from types import MappingProxyType
import zipfile

HOUR, DAY, MS = 3_600_000_000_000, 86_400_000_000_000, 1_000_000
START = 1641168000000000000
ENTRY, EXIT, END = START+HOUR, START+7*DAY+HOUR, START+7*DAY+HOUR+2*MS
NAMES = ("ETHUSDT", "BTCUSDT", "SOLUSDT", "ETHBTC")


def positive(text):
    if type(text) is not str:
        raise TypeError("source values must be decimal strings")
    number = Decimal(text)
    if not number.is_finite() or number <= 0:
        raise ValueError("positive finite source price required")
    return number


@dataclass(frozen=True, slots=True)
class Bar:
    opened_at: int
    opening: str
    closing: str
    source_row: int
    row_hash: str

    def __post_init__(self):
        if type(self.opened_at) is not int or self.opened_at % HOUR or type(self.source_row) is not int or self.source_row < 0:
            raise ValueError("regular UTC-hour source ordinal required")
        positive(self.opening)
        positive(self.closing)
        if (type(self.row_hash) is not str or len(self.row_hash) != 64
                or any(c not in "0123456789abcdef" for c in self.row_hash)):
            raise ValueError("source row hash required")


@dataclass(frozen=True, slots=True)
class DecisionView:
    cutoff: int
    available_at: int
    prices: tuple


@dataclass(frozen=True, slots=True, init=False)
class SpotMarket:
    """Only immutable bars are shared; view identity never includes suffix custody."""
    rows: object
    pins: tuple
    identity: str

    def __init__(self, series, pins=()):
        sources = {}
        for name, values in series:
            if name not in NAMES or name in sources:
                raise ValueError("unique registered spot symbol required")
            values = tuple(values)
            if not values or any(type(b) is not Bar for b in values):
                raise TypeError("immutable Bar records required")
            if any(b.opened_at <= a.opened_at for a, b in zip(values, values[1:])):
                raise ValueError("strictly chronological source rows required")
            sources[name] = MappingProxyType({b.opened_at: b for b in values})
        frozen_pins = tuple(sorted(tuple(p) for p in pins))
        identity = dict(pins=frozen_pins, rows=tuple((name, tuple((b.opened_at, b.opening,
            b.closing, b.source_row, b.row_hash) for b in values.values())) for name, values in sorted(sources.items())))
        object.__setattr__(self, "rows", MappingProxyType(sources))
        object.__setattr__(self, "pins", frozen_pins)
        object.__setattr__(self, "identity", hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest())

    def bar(self, name, opened_at):
        try:
            return self.rows[name][opened_at]
        except KeyError as error:
            raise ValueError("exact source row missing; no fill or price substitution") from error

    def view(self, cutoff, names):
        if type(cutoff) is not int or cutoff % HOUR != MS:
            raise ValueError("decision clock must be UTC hour plus one ms")
        names = tuple(names)
        if not names or len(names) != len(set(names)):
            raise ValueError("nonempty distinct decision source roles required")
        previous = cutoff//HOUR*HOUR-HOUR
        rows = tuple((name, self.bar(name, previous)) for name in names)
        view = DecisionView(cutoff=cutoff, available_at=previous+HOUR+MS,
            prices=tuple((name, b.opened_at, b.closing, b.source_row, b.row_hash) for name, b in rows))
        encoded = json.dumps(asdict(view), sort_keys=True, separators=(",", ":")).encode()
        return view, hashlib.sha256(encoded).hexdigest()


def load_market(root):
    """Recheck the selected-week custody pins; decode four small original CSVs."""
    root = Path(root)
    lane = root/".maturin/q121-16-4/attempt-001"
    witness = lane/"remaining-admission/source-week-01"
    grant = json.loads((root/"docs/upgrades/q121-16-4/stage1_pure_admission.json").read_bytes())
    for name, key in (("receipt.json", "selected_week_receipt_sha256"),
                      ("source-pins.json", "selected_week_pins_sha256")):
        path = witness/name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != grant[key]:
            raise ValueError("selected-week witness differs from Stage1 source admission")
    receipt = json.loads((witness/"receipt.json").read_bytes())
    if receipt["status"] != "PASS_SELECTED_WEEK_SOURCE_UNITS_ONLY":
        raise ValueError("original selected-week source witness required")
    pins = json.loads((witness/"source-pins.json").read_bytes())
    for name, digest in pins.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("relative custody pin required")
        path = root/name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("retained source/proposal custody changed: "+name)
    paths = (root/".maturin/q121-16-3/attempt-001/market-pack/history-202001-202403/spot/ETHUSDT-1h-2022-01.zip",
        lane/"collection-01/btcusdt-2022-01-zip.body", lane/"collection-01/solusdt-2022-01-zip.body",
        lane/"collection-01/ethbtc-2022-01-zip.body")
    series = []
    for name, path in zip(NAMES, paths, strict=True):
        raw = path.read_bytes()
        if len(raw) > 131072:
            raise ValueError("bounded retained archive required")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if archive.namelist() != [name+"-1h-2022-01.csv"]:
                raise ValueError("exact archived CSV member required")
            info = archive.infolist()[0]
            if info.file_size > 1024**2 or info.is_dir():
                raise ValueError("expanded member exceeds source budget")
            body = archive.read(info)
        rows = []
        for ordinal, row in enumerate(csv.reader(io.StringIO(body.decode("utf-8-sig")))):
            if len(row) != 12:
                raise ValueError("twelve original source columns required")
            opened = int(row[0])*MS
            if START-DAY-HOUR <= opened <= EXIT:
                if int(row[6])*MS != opened+HOUR-MS:
                    raise ValueError("irregular source close is not an hourly bar")
                rows.append(Bar(opened, row[1], row[4], ordinal,
                    hashlib.sha256(",".join(row).encode()).hexdigest()))
        if [b.opened_at for b in rows] != list(range(START-DAY-HOUR, EXIT+HOUR, HOUR)):
            raise ValueError("complete selected source window required")
        series.append((name, tuple(rows)))
    return SpotMarket(series, pins.items())
