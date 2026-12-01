# Modeled business response stream frontier /130

The Rust V6 event-driven modeled order stream now admits an authored response
whose effect or client receipt follows the current chunk horizon. The root seals
the bounded business response plan. Append checks preserve that plan. Native
order and accounting effects use the exchange clock, and strategy feedback
arrives on the declared client clock. A new paired native wheel advertises
`financial_stream_business_frontier_v1`.

## Reproduced and fixed

The exact /129 wheel pair refused stream horizons 12 and 14 while processing the
same authored acceptance successfully in one run through horizon 18. The
response takes effect at 13 and reaches the client at 16. Native request
lowering applied the finite simulation horizon check to the resumable stream.
The stream now allows sealed future response events and the finite simulation
retains its response horizon check.

The oracle uses two opposing physical books, foreign funding, and per-fill
fees. The same inputs exercise isolated margin and pooled cross margin.
With one eligible lot at 49, a two-lot reduce-only IOC fills one lot at 13
and cancels the remainder. Alpha has three lots and a realized amount of −51.
Alpha's foreign cash is 125. The client still sees four lots before 16.
Beta retains its short and both currency balances. An insufficient FOK is atomic.
A replaced quote outside the limit and a rejected placement produce zero fills.

A partially filled GTC holds 53 units of foreign cash during pending cancel.
An accepted cancel at 16 releases that reserve and prevents the quote at 17
from filling. A refused cancel permits one lot at 49 at 17. The cancellation
response reaches the client at 19 and the additional fill reaches it at 20.
A rejected attempt to rewrite a sealed response leaves the generation intact.

## Local qualification

- 183 focused source cases on the freshly built native wheel and
  413 installed-wheel cases passed. The suite includes existing
  TP/limit, maintenance price-grid, carry, correction and accounting cases.
- Three fresh-process restores prove the pre-acceptance, post-fill and
  post-cancel-refusal checkpoints. The /129 pending-receivable packet also
  restored under the current wheel pair with identical final client, cash and
  outcome data. The /129 native wheel rejects the new partial-horizon route.
- The direct and sdist-rebuilt core wheels matched byte for byte. A fresh
  offline install verified the rebuilt wheel and paired native imports, then
  reused the installed regression receipt for the identical bytes.
- The Rust engine and its test inputs matched /129 across
  441 files. The sealed engine result has 1,095 passing
  tests and 12 ignored tests. The current native extension was built once
  and measured through the focused, installed and cold runtime checks.
- Architecture and documentation link checks passed. Reclaimed
  304,140,288 filesystem bytes and kept both artifact
  paths and all sealed receipts.

## Remaining scope

Generated maintenance IOC with authored business acknowledgement, arbitrary
native liquidity and asynchronous authority, generalized outcome and restore,
native margin, FX and hedge qualification, and phases 16.7 and 16.8 remain
open. Legacy V2/V3 retains its historical results. The historical Rust case
still lacks boundary evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC identify declared modeled price paths. CI and release await
approval.

[Machine-readable result](business_response_stream_frontier_result.json).
