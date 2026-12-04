# ADR-Q121-023: Actual-dispatch FX basis for physical account actions

Status: admitted implementation scope after local63654d8. Default V2 foreign
authority guards remain. No CI/release/push/default matching promotion.

Add an explicit FX reporting basis on the existing native financial result,
without a new endpoint, financial account or execution replay. An original typed
request must match its retained BEFORE execution binding, including transport,
initial state, quotes, events and revisions. Actual captured native dispatch
and retained observations bind quote eligibility; timestamp sorting or terminal
FX alone cannot supply a historical fixing. Keep the trusted-Python provenance
boundary; a freely supplied request/result pair is not execution authority.

Static replay with no carry, product or order owner has no CausalClock sidecar.
In that explicit case only, its immutable before-bound constant FX input and
actual native journal root clocks provide fixing authority. Record this as a
distinct static-journal authority with null event/dispatch IDs, never a fabricated
native dispatch. Any dynamic owner still requires the retained actual clock.

Use a typed versioned policy and immutable fixing/source witnesses. The declared
model values monetary native counts at actual native dispatch using then-known,
valid FX to the reporting currency. This is as-booked reporting, not recovery
of unobserved venue/economic FX history. Exact native currency amounts convert
through the existing native binary boundary: `native_float`, observed f64 FX,
then `book_float`'s quantum/rounding/precision law per monetary root. It is an analytical FX
basis, not spendable cash, order admission, risk collateral or a trading fill.
Source review supersedes the initial exact-binary-rational proposal: that could
disagree with native intermediate rounding at ties. Genuine design preimages
are retained; the native arithmetic boundary is the accepted V1 policy.

Retain authoritative cash and fee/funding vintages. Current corrected roots use
their original qualified dispatch fixing; separately posted payment adjustments
retain their own actual fixing. Capital crossing each declared action boundary
is valued once; internal transfers are not contributions. Flat foreign opening
Available capital may receive an explicit qualified opening FX basis without
bypassing position, liability or resource lifetime requirements. Terminal foreign
cash remains subject to the declared actual-conversion completion contract.
No equity-series PnL or invented trade population supplies this action basis.

Complete imported histories must retain all required original request/clock/FX
sources. Unbound derived roots, invalid/stale/future rates, unknown ordering,
incomplete prior state or unsupported FX-dependent products remain unavailable.
Use shared request/cash/current-vintage/funding/clock contracts; qualify raw,
recorded and funding roots where their original authority is retained. Do not
infer arbitrary package or product lineage from labels or coincident IDs.

Source proof and exact original-book joins precede new money. Reuse all1125raw
original paths/native11, including six22cash controls whose original requests
were frozen before execution. An explicit later reporting lens must not rewrite
their original report or claim a different before-execution action membership.
Forecast up to four distinct controls per source/wheel/sdist (12root calls,
three total spot fills) is not an execution roster. Planned controls separate
changing capital FX, opposite same-availability quote/fee orders, and foreign
opening capital followed by actual conversion. Freeze exact inputs/oracles first.

One worker/thread; source/cold RSS512MiB, producer/installed2GiB, available
RAM512MiB. Retained512+16MiB/scratch1GiB/reserve5GiB beyond full remaining peak.
No native rebuild is admitted initially. Capture actual outputs before oracles;
never rerun completed accounts for a reader repair. Current source/installed,
cold, docs/migration, two protected SHA reads/host ownership cleanup and local
commit gate exit. Keep current22/06sites, artifacts/data/private strategy/raw/
FAILs/cache/archive. General outcome/restore/native margin/partial/async/FX/hedge
remain required beyond actual proved scope; main arb/orderbook/FFI stays held.
