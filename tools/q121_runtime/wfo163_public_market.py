"""Prepare public recipe facts once, outside every financial/optimizer loop."""
import hashlib
from pathlib import Path

import pandas as pd

from examples._q121_carry_inputs import CarryFacts
from tools.q121_runtime.wfo163_boundary import CLOSING_TIME_MS,PURPOSE,load_closing_funding
from tools.q121_runtime.wfo163_data import ZIP_LIMIT,verify_archive
from tools.q121_runtime.wfo163_hybrid import _read,_rows,_hash_parts,load_hybrid_market


def prepare(pack,review,supplement,*,start,stop):
    facts = load_hybrid_market(pack,start_open_ms=start,end_open_exclusive_ms=stop,fact_review=review)
    selected = {kind:{} for kind in ("spot","perpetual","funding")}
    for frame,kind in ((facts.spot,"spot"),(facts.perpetual,"perpetual"),(facts.funding,"funding")):
        for i,j in zip(frame.source_index,frame.source_row,strict=True):
            selected[kind][(int(i),int(j))] = None
    # The raw CSV decimal spelling, not a float->decimal approximation, enters
    # the exact native financial boundary. Reverification is preparation only.
    for i,source in enumerate(facts.sources):
        name = Path(source.relative_path).name
        matches = [path for path in Path(pack).glob("*/"+source.kind+"/"+name) if path.is_file()]
        if len(matches) != 1:
            raise ValueError("public recipe source must have one exact retained archive")
        path = matches[0]
        digest,body = verify_archive(_read(path,ZIP_LIMIT),_read(path.with_suffix(".zip.CHECKSUM"),512),name)
        if digest != source.archive_sha256 or hashlib.sha256(body).hexdigest() != source.csv_sha256:
            raise ValueError("public recipe source changed after normalized preparation")
        for ordinal,at,row in _rows(body,source,start,stop):
            key = (i,ordinal)
            if key in selected[source.kind]:
                selected[source.kind][key] = ((at*1_000_000,row[2]) if source.kind == "funding"
                    else (at*1_000_000,row[1],row[4]))
    if any(value is None for rows in selected.values() for value in rows.values()):
        raise ValueError("public recipe missing original decimal source row")
    rows = {kind:tuple(sorted(values.values())) for kind,values in selected.items()}
    closing = load_closing_funding(supplement,closing_time_ms=CLOSING_TIME_MS,purpose=PURPOSE)
    if stop != closing.calc_time_ms:
        raise ValueError("public source preparation requires the registered exact closing boundary")
    rates = rows["funding"]+((closing.calc_time_ms*1_000_000,closing.source_row[2]),)
    carry = CarryFacts(rows["spot"],rows["perpetual"],rates,
        _hash_parts([facts.identity,rows["spot"],rows["perpetual"],rates]))
    perp = facts.perpetual
    # Native financial windows use hourly close-boundary labels01:00..00:00.
    # The intrabar recipe separately documents its bar-label/physical-open map.
    frame = pd.DataFrame({name:getattr(perp,name) for name in ("open","high","low","close","volume")},
        index=pd.to_datetime(perp.open_ms+3_600_000,unit="ms",utc=True))
    return frame,carry,facts
