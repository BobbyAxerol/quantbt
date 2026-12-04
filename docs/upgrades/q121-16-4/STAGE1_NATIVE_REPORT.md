# Stage 1 Native Pilots: Stopped At Behavior Gate

Status: **STOPPED_SCOPE_RECONCILED_NOT_ACCEPTED**. Not eight-pilot PASS and not
whole Q121-16.4 PASS. Two of eight allowed sessions were spent; six are NOT_RUN.
Read the [owner grant](stage1_native_admission.json),
[original recipe](STAGE1_NATIVE_PILOT_PROPOSAL.md),
[inventory](STAGE1_NATIVE_INVENTORY.md) and
[phase](../../../upgrade/implement.md#q121-16-4).

## What Was Implemented And Qualified

- Cold report mapping to exact per-fill/per-currency arithmetic, original
  opportunity capacity and actual predecessor resource ceilings. No Python
  live account, matching engine or margin model was introduced.
- Independent native-wallet/NAV reconciliation at every observation, including
  reservation bucket continuity separately from economic net balances. It
  rejects stale/future FX, unaccounted fees/debt/claims, missing horizons, unknown
  actual tasks and ambiguous same-clock fill prefixes.
- Lossless packet tests for three/four currencies and empty derivatives:
  numeric bits/dtypes/shapes, all24history buffers, package/order headers, exact
  request bytes and corruption/missing-buffer negatives. Hand packet fixtures
  are not financial outputs or accounting certificates.
- Serial owner, aggregate failure-inclusive timing, exact source/artifact
  checks, immutable historical intent custody, create-only session intents,
  no-retry/stop marker and bounded writers. No production/Rust/default changes.
- Final current-source tests: **349 PASS**, zero fail/error/skip in7.24seconds.
  Earlier335/339passing runs qualify their respective earlier source; they are
  not added to349as distinct coverage. Later tests add explicit behavior gates
  so a correct inactive wallet cannot receive future traded-pilot acceptance.

All four original canonical request byte strings/spec/source identities were
rechecked before launch. The exact qualified native0.4.4candidate was restored
without rebuild or site-packages writes. Wheel SHA-256:
`0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.

## Actual Results And Why Execution Stopped

| Registered case | Native sessions | Fills | Rejected entry commands | Native NAV | Accounting |
|---|---:|---:|---:|---:|---|
| Basket base, family |1|0|3|20,000USDT|1,223snapshots reconciled, error0|
| Basket base, generic |1|0|3|20,000USDT|1,223snapshots reconciled, error0|
| Basket adverse, both routes |0|NOT_RUN|NOT_RUN|NOT_RUN|NOT_RUN|
| Triangle base/adverse, both routes |0|NOT_RUN|NOT_RUN|NOT_RUN|NOT_RUN|

Both original complete numeric packets and sealed policies match exactly across
the two routes. All fees and assets remain zero, no money is lost; there is no
evidence of traded partial/resource/exit behavior in these two executions.
This is **not** economic inactivity of a signal alpha: these are prescribed
positive conformance entries, so zero fills fail their intended behavior scope.

The family oracle was inspected after its accounting PASS; the already launched
generic counterpart also completed. Further finance was stopped. The old wrapper
receipts say `PASS_BOUNDED_SPOT_PILOT` because they gated accounting/packet, not
the required positive behavior. Those immutable receipts are retained unchanged;
the current scope disposition overrides any broad acceptance interpretation.
No native execution was repeated to debug or recover them.

### Concrete Builder Error

The research builder declared `upper_price_ticks=10^12` for every spot binding.
Rust market-order admission reserves/tests affordable lots at this declared
worst price, not the later observed candle open. With the registered grids:

| Binding | Upper price in quote/base | Quantity/lot | Gross quote cost of1lot | Entry budget |
|---|---:|---:|---:|---:|
| ETHUSDT |10,000,000,000|0.0001ETH|1,000,000USDT|800USDT|
| BTCUSDT |10,000,000,000|0.000001BTC|10,000USDT|600USDT|
| SOLUSDT |100,000,000|0.001SOL|100,000USDT|600USDT|

All three root budgets afford zero lots even before fees. The triangle root
budget200USDTalso cannot afford its BTC minimum lot at that same declared upper
price. This independently explains why further unchanged cases should not be
spent. Native source `orders/admission.rs::validate_working_order` sets
`reserve_price_ticks` from the upper bound for market style, calls `demand_lots`,
then returns `QUANTITY_MINIMUM` below minimum lots. Exact literal negative tests
retain these values. This is a pilot builder/configuration error, **not a proved
accounting bug or evidence that native spot market orders cannot fill**.

The historical numeric packet did not retain `order.report_reasons` strings;
the exact runtime reason text is therefore **NOT_RETAINED**, not recovered or
invented. `QUANTITY_MINIMUM` above is the independently source-reproduced path,
not a quoted original report. The future producer now keeps the original reason
strings in a checked sidecar before audit. Existing packet/numeric/raw history
remains intact; no old receipt is rewritten to pretend that text was captured.

### Closure In The Current Code, Not An Unapproved Request Change

Current acceptance requires the registered fills/resource branches and adverse
residuals; zero-fill accounting PASS is explicitly insufficient. A persistent
scope-stop marker blocks subsequent finance. Four original request hashes,
price bands, source and economic assumptions remain unchanged. The native core,
fees, margin gates and financial arithmetic have not been patched.

Repairing those price bands changes the sealed request. A
[prospective bounded-band successor](STAGE1_BAND_SUCCESSOR_PROPOSAL.md) therefore
requires separate owner approval; unused sessions do not authorize a modified
request or automatic retry. Other families/16.5/CI/release remain unactivated.

## Cost And Retained Evidence

Nine guarded commands total **54.952052 /1,200seconds**, including three test
revisions, two source/packet preflights, exact restore, two finance wrappers and
stopped-scope cold readback. No financial failure/retry/build/HTTP/optimizer.
Public simulate times are0.024567/0.027189seconds on these **inactive** cases;
they are not an active-workload speedup or completed-pilot performance claim.
Final stopped readback inspects2,446original snapshots and one full parity pair
in0.960626seconds (inside a5.521177-second guarded command).

Peak measured owner-tree RSS239,280,128bytes; peak scratch30,859,264bytes.
Evidence root: `.maturin/q121-16-4/attempt-001/stage1-native/`.
`scope-stop.json` retains literal source diagnosis; `diagnostic-01/` retains
decoded original packets. `commands/readback-stop-01/cold.json` SHA-256:
`093cd964daff7c52da65603ab15a40b5d561d7579e10ce70732d47c1a31b26e8`.
Final operational-source manifest SHA-256:
`1b705eaf60a8b77ac8e8f060869d026387afe0d1672ddebfcdc7b18883f77000`.

[Cleanup](../../maintenance/Q121_16_4_STAGE1_NATIVE_CLEANUP.md) verifies167host
PIDs/7,046protected files,0busy/mismatch, removes only the two approved inactive
scratch roots. Observed free-byte change+44,064,768; retained63,721,472bytes is
below128MiB. Cleanup5.495079seconds plus diagnostic0.027757and the separately
recorded tiny source diagnosis remain additional work, not hidden/reused budget.
All original16/4/9financial intents, both new stopped-control intents, raw source,
exact artifacts, failures, Git and environments remain. No service is stopped.
