# Durable funded linear product action settlement

The same native and core artifacts as the
[static qualification](PHYSICAL_ACTION_PRODUCT_FUNDING_REPORT.md) were used
for fresh-process restores under isolated and pooled cross margin. The
public stream and its actual account books retain corrected orders, revised
funding, paid linear expiry claims and delayed conversion receipts. The
caller payload is verified byte-for-byte at 1 MiB.

| Observation | New fills | Inherited fills | Actual native state |
| --- | ---: | ---: | --- |
| 5 | 3 | 0 | Both original physical accounts and the first exit are committed |
| 10 | 1 | 3 | The reduction correction, funding payment and rate revision are retained |
| 19 | 1 | 4 | The expiry lot and paid claim are in the journal, with claim feedback pending |
| 29 | 2 | 5 | Both real currency conversions settle, with Beta's feedback pending |
| 35 | 0 | 7 | The append delivers receipt callbacks at 31 and 33 |

A distinct early-finalized branch at 29 closes Alpha at its real receipt 29.
Alpha has net PnL 60, fees 5 and funding cost 14. Beta stays pending. At 35
Beta closes at 33 with net PnL −96. The two closed actions have net PnL −36,
fees 12, funding cost 14, and win rate 50%. Physical cash ends at 1,260 and
1,104, with all FX balances and position quantities flat. Isolated eligible
collateral is 1,260 and 1,104. Pooled eligible collateral is 2,364.

Cold comparison covers 12 durable books, four independent intact static
controls, 10 fresh restores, 18 new fills including the separate early
branch, and 48 inherited fill observations. It verifies native fee, cash,
position, funding, product and resource tables and matches receipt source,
owner, time and dispatch status. Internal IDs and dispatch ordinals are
local to their respective static and callback streams. The reader starts
zero owners and replays zero fills.

The maintained suite passes 57 cases each on source, wheel and wheel built
from sdist. The unchanged artifacts retain the prior 3,319 strict cases
per target and 1,035 Rust passes with 12 ignored. The first test harness
read a work counter before the initial client had advanced. Its original
receipt is kept. All temporary extractions are removed and the exact
archives and accounting evidence remain available.

This qualifies the named durable recorded linear product and FX stream.
General imported ownership, shared packages, arbitrary venue partial or
async rules, general margin/FX/hedge execution and inherited external
custody remain OPEN. Legacy historical dispositions and the current
Nautilus opt-in scope retain their existing acceptance. No CI or release.
