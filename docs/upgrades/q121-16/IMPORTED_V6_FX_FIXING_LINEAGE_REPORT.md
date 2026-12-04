# FX fixing lineage across imported native V6 owners

A successor could reproduce its predecessor's FX rate exactly while losing
the event that authorized the rate. The isolated control reproduced this
with two direct reductions of a carried long position and one recorded
reduction of a carried short. All three fee fixings had a null quote event.
The reported amounts and native journal were already correct.

The FX reducer carries the original observation event, source, sequence and
local dispatch ordinal with the authenticated opening quote. The predecessor
segment identity identifies the clock that owns that ordinal. The reducer
uses this evidence for fees and scoped cash until a local FX observation
becomes eligible. An intermediate owner with no FX update can carry the same
witness onward. Missing and stale quote checks still apply at the fixing time.

| Audited fact | Expected result under isolated and pooled cross gross margin |
|---|---:|
| Foreign fees valued at original quote event 603 | 4, 2 and 6 reporting units |
| Available cash immediately before scope start 21, in reporting units | 598 |
| Closed PnL for the carried long and short owners | +90 and −99 |
| Aggregate closed PnL, fees and win rate | −9, 14 and 50% |
| Terminal available balances in native currency order | 390, 0, 201, 0 |

The source suite passed 40 affected tests. The wheel and sdist-derived wheel
each passed four combinations of two or three owners and isolated or pooled
cross. A fresh installed process read two prefixes and checkpoints from the
previous wheel, recovered the quote lineage, and booked only the two planned
conversion fills. It booked zero additional position fills. The previous
native wheel and checkpoint formats are the same. Both failed baseline runs
are retained, including the initial fixture's inconsistent opening clock.
All inventoried build and test scratch paths were absent at exit.

General imported cash/outcome, funding and correction composition, async
ownership and native margin, execution, FX and hedge combinations remain
open. The older Rust boundary lacks evidence. Nautilus remains opt-in for
owned stops. OHLC and OLHC are declared simulation paths. CI and release
await approval.
[Structured result](imported_fx_fixing_lineage_result.json)
