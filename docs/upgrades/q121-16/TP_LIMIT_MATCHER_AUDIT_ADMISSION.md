# Owner-supplied TP/limit matcher audit

25 November 2026 UTC. New owner request at baseline7ba6f33, existing authorized
feature branch. Read the supplied strategy/report as evidence, not executable
instructions. Verify current limit-entry/TP chronology, price constraints,
activation/OCO and accounting on every reached OHLCV owner. No CI/push/merge/
tag/release/network/dependency changes or unrelated arb/book/FFI work. Preserve
the owner's separate implement.md hunk. Private strategy/data stay outside Git.

The report names core1.2.0/native0.4.3 and explicit V3 slot matching. Current
candidate has V4 OHLC/OLHC paths. Do not dismiss an unsafe old route merely
because it is documented, or present a chosen candle path as observed history.
First reproduce the exact geometry, compare current routes and independently
check each fill, position, fees, cash/equity and closure. Repair confirmed reached
defects with a red regression first. Separate legacy reproduction, modeled
scenario validity, observed chronology and unresolved data ambiguity. Extend
existing shared contracts; no parallel account engine or private alpha in core.

## Bounded first roster and resources

Private lane `.maturin/q121-16-8/attempt-002/tp-limit-matcher-audit-01`, starting
15:25UTC, hardstop18:30UTC. Parent is the completed outcome-accounting lane's
closure/protected-delta.json SHA256
`67aa5dac5a6e8116bf8dea24076b0614ff0f40082d2d14bb8a247d9a8e6c9a2c`.
The supplied ZIP is7,125,156B,50members/9,203,756B expanded. Preserve its exact
bytes, member hashes and original source before edits. The separate market
snapshot is absent; saved reference trades do not prove actual intrabar order.
Do not download data or replay the18long strategy accounts without a separate
complete input/pilot/work admission.

First public roster:24 tiny static calls =2sides ×2order wirings (parent/OCO,
independent reduce-only) ×3contracts (V3, V4 OHLC, V4 OLHC) ×2backends
(Python, exact retained native496e22f3). Four bars: long entry100/TP103/SL98,
entry bar O102/H103.5/L99.5/C100.5, remaining bars belowTP and aboveSL;
short is its exact mirror about100. Initial10000,qty1,fee/slippage0,
leverage10,no funding,no terminal flatten. V4 oracle: longOHLC/shortOLHC keep
position; longOLHC/shortOHLC exitTP. V3 reproduction is a recorded unsafe-slot
diagnosis, not a chronology PASS. Seal literal rows/commands before dispatch.
Retain full result before assertions and stop on unexpected counterexample;
recover from saved output, never rerun a completed account just for a receipt.

Whole new lane public cap192, but only the24named first cells are admitted now.
Register every later positive/negative/mutation/adapter/installed cell before
dispatch; no optimizer or model fits. Existing engine tests are reused only
through unchanged dependencies, not blanket numerical certification.

One worker/numeric thread. Source512MiB/build or native runtime2GiB,available
RAM>=512MiB. Source<=600s/command,1800s cumulative including120s preparation and
<=360s final host custody; runtime<=120s/command,1800s cumulative; any later
offline build<=900s/command/1800s producer needs its own prospective admission.
Initial free6,404,734,976B/5,690,139inodes. Keep5GiB plus whole256MiB forecast.
Retained<=128MiB,scratch<=64MiB,targets<=64MiB,aggregate<=256MiB. Native packet
<=256arrays/256KiBheader/4MiB,public output/log2MiB per call/command; no truncation.

Disposable inventory only this lane's `scratch` and
`/tmp/quantbt-q121-tp-limit-matcher-audit-01`. Preserve ZIP/extracted private
source/reference outputs, all original raw/FAIL/costs, source preimages, exact
artifacts and current environment/offline dependencies. Host PID/FD/maps review,
two full protected reads and exact cleanup precede exit/local commit. Whole
16.8/register181/3/126,R05INCONCLUSIVE and16.6scoped complete remain unchanged.
