# Native Campaign Actions And Short-Gap Public Controls

21 November 2026; baseline `514ed95`. Approved P0--P3/EXM04--05, within16.7.
[Admission](INTRABAR_ACTION_PUBLIC_ADMISSION.md),
[index](intrabar_action_public_result.json),
[cleanup](../../maintenance/Q121_16_7_INTRABAR_ACTION_PUBLIC_CLEANUP.md).
Complete only with the index's final terminal custody receipt. These are
deterministic execution/accounting controls, not an economic alpha study.

## Actual Endpoint Evidence

Six once-only `QuantBTEndpoint.intrabar_bracket_rust(...).backtest(...)` accounts
use the current25853558native wheel and source core. All public constructors
and prepared requests passed before the first account. No optimizer, build,
JIT, long study or financial retry. Source arithmetic/header/custody gates:
14distinct nodes, eight unchanged PASS reused plus six focused successor nodes;
architecture and actual/cold packet checks PASS. Four final publication nodes
and host/twohash/exactcleanup are required by the index.

Modeled USD account/index-point prices,1000opening equity,10entry units,
leverage2/MM0.005,fee0.0004 except the zero-fee funding control. Four TP levels
each exit2units; runner2. Explicit next-open/actual-fill quotas and OHLC/OLHC
paths, no terminal flatten. This is not real-market/venue calibration.

| Actual Control | Closed Actions | Net Wins | Net Action Record (USD) | Final Equity (USD) | Fees | Funding Cost |
|---|---|---|---|---|---|---|
|Long four TP then runner stop|1|1|179.128|1179.128|0.872|0|
|Long partial TP then stop|1|0|-60.776|939.224|0.776|0|
|Long adverse stop-first|1|0|-100.760|899.240|0.760|0|
|Open long runner after TP/funding|0|0|12realized on open action|1012.000|0|8|
|Short carried-gap favorable path|1|1|179.272|1179.272|0.728|0|
|Short carried-gap adverse path|1|0|-60.824|939.176|0.824|0|

Tiny f64 representation differences are retained, not rounded in evidence.
Literal oracle tolerance1e-8/rtol1e-12 was not relaxed.

## What This Proves

**Partial TP is not a campaign win.** In the second control,2units exit at110
and8at90 after an entry10at100. Gross20-80=-60; fees0.776 produce net-60.776.
There are three fills but one closed action and zero wins. Official metrics
and text use that denominator, not TP count or positive account bars.

**Open is not closed.** The fourth control exits2at110, retains8at100 and pays
funding8. Realized gross20 minus funding8 gives12; no unrealized PnL at final
mark100. The action remains open. Closed-action count0, win rate null with
support status, not0% or100%; open realized/unrealized attribution remains.

**Open-gap processing precedes later extremes.** Both mirrored short controls
enter10at100 on bar1. Bar2 opens85, already throughTP90:2units fill at90 under
conservative TP-gap pricing before the later path. Favorable OLHC then exits
2at80/70/60 andrunner2at110, gross180/net179.272. Adverse OHLC stops the
remaining8at110, gross-60/net-60.824. The opening TP survives both policies;
no use of a later low/high to change what was eligible at open. These two
genuinely missing public short-gap cells now have actual evidence; existing
long/generic chronology witnesses were reused, not rerun wholesale.

**Authority and accounting agree.** Full accepted inventory, all ordered fills,
fees/funding/equity and public/native projections match. Native uint64 IDs are
retained exactly and readonly in the typed source. One roster covers the actual
episode; gross/fee/funding/net agree once, with zero extra shared adjustment.
Each result's account reconciliation residual is within the registered oracle
tolerance. Official `closed_outcomes_v1.closed_action` and the separate **Closed
Campaign Actions (Net)** text reflect these facts. Cold checks read all six full
packets and reject stale/modified accounts without executing another account.

## Output, Failure And Recovery

Each full raw native return is captured before adapter assertions; public
result and complete report are saved before the oracle. Six durable debit
records attest six financial intents, not seven. Canonical financial JSON is
at most40,092B; each native output has29arrays, at most1191numeric bytes and
6396header bytes. Full public/report pickles and readable/canonical reports
are retained. All measured caps stay below the original limits; this is fixed
input measured admission, not a general static bound.

The first control's packet/header measurement hit legacy native positive
infinities in CAGR/profit-factor scalars. Its financial output was complete;
no output was clipped or replaced. The
[header successor](INTRABAR_ACTION_PUBLIC_HEADER_SUCCESSOR.md) uses the existing
canonical non-finite tags solely for measurement, preserving the raw values.
Strict new campaign JSON uses explicit finite/status/null results. Legacy raw
aggregate scalars are not newly certified as finite official metrics by this
control. The original FAIL remains; cold audit certifies the saved account,
then only five unattempted accounts execute.

A successor source assertion initially mistook the cold-reuse branch for a
fresh execution. The [branch successor](INTRABAR_ACTION_PUBLIC_BRANCH_SUCCESSOR.md)
checks the actual fresh branch and adds a negative reordered-output fixture;
eight valid nodes are reused, one corrected/four pending/one new run. That FAIL
and all costs remain. Neither failure changed core/Rust/accounting or caused
a financial retry. No repeated optimizer/research evidence was manufactured.

## Custody And Remaining Scope

Final publication requires seven genuine document preimages, complete inherited
hashes twice and host PID/FD/maps twice. Remove only exact ignored inactive
staging/test scratch after archive/readback; retain all original/current/failed
packets, artifact/source, data, scientific evidence, cache and environments.
Cleanup records actual free-space change and fresh staging is needed next use.

Supported synchronous MTP action reporting and these two short-gap cells are
qualified in scope. This is not partial-parent/async-cancel/settlement action
authority, arbitrary generic or financial package closure, venue-native matching,
new performance/whole-WFO proof or final installed consumer qualification.
See the [remaining execution burndown](EXECUTION_REMAINING_BURNDOWN.md).
P0--P3/R04/R05/Q121-16.7/16.8 remain open; no CI, push, release or promotion.
