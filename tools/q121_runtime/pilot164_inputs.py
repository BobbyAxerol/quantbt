"""Prepare the approved pilot's original decimals once, never during execution."""
import hashlib
from pathlib import Path

from examples._q121_carry_inputs import CarryFacts
from .wfo163_data import ZIP_LIMIT, verify_archive
from .wfo163_hybrid import _hash_parts, _read, _rows, load_hybrid_market


def prepare(root):
    old = Path(root)/".maturin/q121-16-3/attempt-001"
    review, pack = old/"market-facts-review-v3.json", old/"market-pack"
    if hashlib.sha256(review.read_bytes()).hexdigest() != "d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78":
        raise ValueError("original source review required")
    start, stop = 1640995200000, 1641859200000
    market = load_hybrid_market(pack, start_open_ms=start, end_open_exclusive_ms=stop, fact_review=review)
    selected = {kind:{(int(i),int(j)):None for i,j in zip(frame.source_index,frame.source_row,strict=True)}
        for kind,frame in (("spot",market.spot),("perpetual",market.perpetual),("funding",market.funding))}
    for i,source in enumerate(market.sources):
        name = Path(source.relative_path).name
        paths = list(pack.glob("*/"+source.kind+"/"+name))
        if len(paths) != 1:
            raise ValueError("one retained original archive required")
        path = paths[0]
        digest,body = verify_archive(_read(path,ZIP_LIMIT),_read(path.with_suffix(".zip.CHECKSUM"),512),name)
        if digest != source.archive_sha256 or hashlib.sha256(body).hexdigest() != source.csv_sha256:
            raise ValueError("raw decimal source changed")
        for ordinal,at,row in _rows(body,source,start,stop):
            key = i,ordinal
            if key in selected[source.kind]:
                selected[source.kind][key] = (at*1_000_000,row[2]) if source.kind == "funding" else (at*1_000_000,row[1],row[4])
    if any(v is None for rows in selected.values() for v in rows.values()):
        raise ValueError("missing original decimal row")
    rows = {kind:tuple(sorted(values.values())) for kind,values in selected.items()}
    return CarryFacts(rows["spot"],rows["perpetual"],rows["funding"],_hash_parts([market.identity,rows]))
