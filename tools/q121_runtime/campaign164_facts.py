"""Original-decimal full-period preparation, without financial execution."""
import hashlib
from pathlib import Path

from examples._q121_carry_inputs import CarryFacts
from .wfo163_data import ZIP_LIMIT, verify_archive
from .wfo163_hybrid import _hash_parts, _read, _rows, load_hybrid_market

START, STOP = 1640995200000000000,1704067200000000000
HOUR = 3_600_000_000_000
REVIEW = "d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78"


def prepare(root):
    """Read fixed retained scope once; no cache, repair, native import or account."""
    old=Path(root)/".maturin/q121-16-3/attempt-001"
    review,pack=old/"market-facts-review-v3.json",old/"market-pack"
    if hashlib.sha256(review.read_bytes()).hexdigest()!=REVIEW:
        raise ValueError("original retained source review differs")
    # Closing-source hour is custody/valuation only, never another trade.
    # A funding calc shortly after opening needs the last already-closed 2021
    # candle. Read that existing hour; it is not a pre-opening account event.
    start,stop=(START-HOUR)//1_000_000,(STOP+HOUR)//1_000_000
    market=load_hybrid_market(pack,start_open_ms=start,end_open_exclusive_ms=stop,fact_review=review)
    selected={kind:{(int(i),int(j)):None for i,j in zip(frame.source_index,frame.source_row,strict=True)}
        for kind,frame in (("spot",market.spot),("perpetual",market.perpetual),("funding",market.funding))}
    for i,source in enumerate(market.sources):
        name=Path(source.relative_path).name;paths=list(pack.glob("*/"+source.kind+"/"+name))
        if len(paths)!=1:raise ValueError("one original archive per source required")
        path=paths[0]
        digest,body=verify_archive(_read(path,ZIP_LIMIT),_read(path.with_suffix(".zip.CHECKSUM"),512),name)
        if digest!=source.archive_sha256 or hashlib.sha256(body).hexdigest()!=source.csv_sha256:
            raise ValueError("original decimal archive/member differs")
        for ordinal,at,row in _rows(body,source,start,stop):
            key=i,ordinal
            if key in selected[source.kind]:
                selected[source.kind][key]=(at*1_000_000,row[2]) if source.kind=="funding" else (at*1_000_000,row[1],row[4])
    if any(value is None for rows in selected.values() for value in rows.values()):
        raise ValueError("original decimal source row is missing")
    rows={kind:tuple(sorted(values.values())) for kind,values in selected.items()}
    return CarryFacts(rows["spot"],rows["perpetual"],rows["funding"],_hash_parts([market.identity,rows])),market
