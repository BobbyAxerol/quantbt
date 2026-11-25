# V1.1 Execution Clock Contract

The frozen [actual public ambiguity roster](../upgrades/q121-16/ORDER_AMBIGUITY_PUBLIC_CONTROLS_REPORT.md)
now qualifies14successful returns/two explicit capacity errors on exact current
native0.4.4: typed/compat static, callback/prepared dense/scalar and declared
window support. Money is unchanged by capture; first ambiguity survives later
fill/cancel/expiry, unobserved stays null and empty is explicitly available.
Future-window mutation does not change the earlier prefix. This is bounded
public proof,not whole WFO/venue fidelity or final installed-pair certification.

Current native public/window ambiguity bridges have
[compiled library/artifact evidence](../upgrades/q121-16/ORDER_AMBIGUITY_PUBLIC_NATIVE_REPORT.md):
all29engine/6execution/20FFI named witnesses executed within complete current
library rosters; base/typed/window versioned capability surfaces qualified on
exact native0.4.4wheelb3215511. This is not actual public account/window or
installed-pair qualification; those controls remain open. The historical clock
contracts below keep their own defaults and evidence boundaries.

This document is the Phase 57 specification for the two native-event timing
contracts. It does not change a public default and is intentionally more
precise than a statement such as "next bar".

## Common Clock

OHLC timestamps are **bar-close timestamps**. Bar zero is the immutable
initial snapshot: a command whose explicit timestamp maps to bar zero is
recorded as `OUTSIDE_TAPE` and cannot mutate account state. A command issued
after the final reactive callback is likewise outside the tape because no
future effective bar exists.

For every executable bar, the declared sequence is:

1. Mark carried positions to the close.
2. Evaluate intrabar liquidation under the selected contract.
3. Apply funding scheduled at that close timestamp.
4. Evaluate close-margin liquidation.
5. Expire GTD orders.
6. Apply commands whose effective timestamp is this bar.
7. Match active orders.
8. Activate child orders and cancel OCO siblings in deterministic sequence.
9. Evaluate post-order liquidation.
10. Commit the post-bar account snapshot.

Funding therefore belongs to the close boundary. A dataset whose timestamps
mean bar-open must be relabelled before using this contract; silently treating
an open timestamp as a close timestamp is not certified.

## `event_lifecycle_v2_next_bar_close`

The strategy observes a completed close. A command becomes effective on the
next eligible bar and a market order fills at that bar's close. Limits and
stops retain the frozen legacy unordered-OHLC behavior. This contract is for
historical reproduction, not a claim of venue-native intrabar ordering.

## `event_lifecycle_v3_next_open`

The strategy observes a completed close. A command becomes effective at the
next bar's open. Market orders fill at that open after declared execution
slippage. A favorable limit gap receives the open price; an adverse stop gap
fills at the worse open. If an unarmed stop-limit trigger and limit are both
crossed inside one OHLC bar without a known path, the order is armed and no
same-bar limit fill is claimed. The trace records the ambiguity.

Retained Python static/reactive results expose additive
`metadata["order_ambiguity_history_v1"]` primary-matcher provenance. It preserves
the first ambiguity independently of an eventual fill's current ambiguity code:
code2 is stop-limit path unknown; a later unambiguous fill may correctly remain0.
Never-observed orders have null code/bar; observed/no ambiguity has code0 and
null first bar. Amend keeps an instance; replacement is a new instance. Instance
coordinate and executed-window support are explicit. Missing/omitted/unsupported
history is not measured zero, and no extra lifecycle event is generated.
See [source qualification](../upgrades/q121-16/ORDER_AMBIGUITY_SOURCE_REPORT.md).
The [finite compiled Numba qualification](../upgrades/q121-16/ORDER_AMBIGUITY_NUMBA_REPORT.md)
also covers ten static controls and the omitted-history legacy signature.
Native transport/chronology/checkpoint/installed proof remain separate pending
gates; neither result certifies historical ambiguity on an old native wheel.
The [native archive source increment](../upgrades/q121-16/ORDER_AMBIGUITY_NATIVE_SOURCE_REPORT.md)
defines accepted-native-creation sequence and committed-history transport;
its Rust witnesses have not yet run. It does not enable public factories or
certify native financial behavior merely because pure schema tests pass.
The [subsequent compiled producer qualification](../upgrades/q121-16/ORDER_AMBIGUITY_NATIVE_QUALIFICATION_REPORT.md)
executes current engine/FFI witnesses and checks an exact native wheel. It also
fixes capture-enabled fresh seek falsely claiming an unexecuted prefix as full
support. Public factory/installed history integration remains a separate gate.
The [public consumer/window source increment](../upgrades/q121-16/ORDER_AMBIGUITY_PUBLIC_SOURCE_REPORT.md)
adds opt-in `native_order_ambiguity_capture_limit` (exact int1..65536, default
None). Requested history is independent of report retention and bound to the
actual native owner, explicit half-open window and committed prefix. Typed
requests require a retained runner; direct temporary execution and unsupported
backend/runtime combinations reject, never reconstruct history from fills.
These consumers/new typed/window capabilities are source-qualified only until
current native and actual public/installed gates run; old wheels are not upgraded
by the Python option. Default identity/accounting and legacy timing stay intact.

## Explicit Chronological V4 Candidate

The discoverable `QuantBTEndpoint.event_driven_chronological` constructor
selects this existing owner with a mandatory typed clock/path request and audit
default. See [OHLCV execution](../ohlcv_execution.md). The legacy constructors
keep their original defaults; no current-wheel version implies a clock switch.

`ChronologicalOHLCV1` is a separate opt-in request for
`event_lifecycle_v4_chronological`. It requires verified UTC opening clocks and
a joint modeled `OHLC` or `OLHC` path. The preceding common sequence describes
legacy V2/V3 only; it is not chronological liquidation certification.

V4 marks carried actual inventory at open, expires due orders and checks true
maintenance before admitting opening commands. Negative free initial margin
alone does not establish liquidation. It then walks the remaining path by
first crossings, with maintenance first at ties; children use only the suffix
after activation. At close, price-arrival maintenance precedes expiry, declared
close funding, funding maintenance and final point fills. The close observation
for the next strategy decision is published afterward. Fill-price minimum
notional cannot read the future close.

The current candidate supports modeled last-price risk, full eligible quantity,
gross-cross/net inventory and zero-equity terminal allocation, not venue mark
tiers, isolated/hedge inventory or observed intrabar ticks. Public Python
static/callback/factory controls are qualified in their
[scoped report](../upgrades/q121-16/EVENT_CHRONOLOGY_PUBLIC_REPORT.md). Explicit
public Rust static/callback and bounded static batching have separate
[qualification](../upgrades/q121-16/EVENT_CHRONOLOGY_BATCH_REPORT.md); they do not
certify compiled Numba, typed prepared execution, Strategy IR or whole-WFO
continuity. Legacy V2/V3 IDs, generated bundle and defaults are not redefined.

`run_compiled_tape_score` accepts V4 with prepared markets, compiled source
commands and explicit opens. It reuses that same chronological owner/driver,
retaining online metrics instead of dense paths and full ledgers. Its command
binding validates source against primitive arrays once per call; this admission
cost is disclosed, not a zero-copy or speedup claim. The separate
`chronological_command_timing_fingerprint` distinguishes exact open/close expiry
boundaries and the complete window profile, but is not a full account/WFO cache
identity. A prepared command tape does not imply a Numba-compiled financial
kernel. See the [route admission](../upgrades/q121-16/EVENT_CHRONOLOGY_SCALAR_ADMISSION.md).

Python V4 retains command metadata used by scoped cancellation. Rust's current
primitive ABI cannot express `CANCEL_ALL` tag/tag-prefix or campaign/cycle/level
filters: static routes reject before account creation; callback dispatch rejects
before sending the unsupported command, retaining any earlier committed account
prefix. It must not silently widen the cancellation. Native scoped-cancel
implementation remains open; ordinary encoded symbol/side/type/ID-group filters
are not rejected by this guard.

## Specialized Intrabar Ordered Risk Candidate

`intrabar_bracket_chronological_v1` is an explicit contract on the existing
single-symbol intrabar owner, not an alias for legacy `intrabar_bracket_v1` or
generic V4. It requires a declared OHLC/OLHC modeled path and post-entry-fee
admission. Opening MTM/maintenance precedes open commands; opening settlement
is followed by another risk check. Actual entry fills are marked to opening
reference before path risk. First-passage order is maintenance, stop, then TP
at ties. At close: price-arrival risk, settlement, risk, endpoint protection;
trailing updates apply to later bars. No later wick changes an already completed
earlier exit. True opening insolvency still liquidates before a normal exit.

The legacy zero-equity liquidation adjustment is retained and reported separately
from realized trading PnL. This is not exchange margin tiers, partial liquidation,
isolated/hedge accounting or observed price sequence. Versioned native handshake
and request/terminal identity prevent old wheels or cached legacy requests from
silently executing it. The single-TP scalar/session Numba owners now implement
the same explicit chronological contract; multi-TP on Numba remains unsupported.
Mode4/5/holdout and final installed proofs remain separate gates. See the
[prospective admission](../upgrades/q121-16/INTRABAR_ORDERED_RISK_ADMISSION.md) and
[compiled qualification](../upgrades/q121-16/INTRABAR_NUMBA_CHRONOLOGY_REPORT.md).

## Selected Multi-TP Policy Handoff

The finite [selected multi-TP handoff qualification](../upgrades/q121-16/INTRABAR_POLICY_HANDOFF_REPORT.md)
authenticates the same policy across27original Mode4/5/mutation accounts and
two original Mayholdout accounts. Equal stored selected dicts share a single
physical execution per profile; source bindings remain distinct. The holdout
is reset-flat,not a carried April--May campaign or an independent-alpha claim.
This does not waive partial-parent/venue-attached/CountOnly/action/final-installed
gates or imply every execution route has the same economic contract.

## Late Parent Attachments

Parent outcome facts belong to the session, not the requested report level.
At effective placement a child resolves the latest accepted parent revision,
including inherited replace aliases. A positive actual fill authorizes
`ON_PARENT_FIRST_FILL`; completed accepted demand/leaves authorizes
`ON_PARENT_FULL_FILL`. A legacy reduce-only fill clipped from10to3 can be
terminal `FILLED` without proving full demand. Accepted amendments govern
subsequent demand; a replacement starts fresh facts.

An eligible late child activates at its own effective bar, never at the earlier
parent fill. Its activation event identifies the resolved physical parent;
the command retains the submitted alias. A known terminal accepted parent
without the required outcome rejects a new child with code7,
`PARENT_OUTCOME_NOT_ELIGIBLE`. Unknown/future parents remain visibly waiting;
self/circular attachment rejects. Already-waiting full-fill children after a
clipped terminal parent retain the legacy waiting disposition, not fictional
full protection. GTD expiry applies to both active and waiting pending orders.

Compact facts retain O(accepted revisions/IDs), **not active-order-only memory**.
Rust uses the existing total-order bound. Reset clears facts; cold diagnostics
expose record/alias cardinalities and capacities, not a claim of exact total RSS.
Bar retry/abort journals only current-bar changes; an explicit committed
in-process checkpoint copies the compact history and restores its alias rights.
The raw capability `native_event_parent_outcomes_v1` gates parent-dependent
native requests; old wheels cannot silently advertise late attachment. Numeric
reactive runtimes require it before arbitrary callbacks. API0.4/core ABI0.5
remain unchanged. These are candidate source contracts until compiled/native
and installed qualification, not certification of an older artifact.

## Hand Examples

For a command observed at close of bar `t`:

| Contract | Effective bar | Market reference price |
|---|---:|---|
| V2 next-bar-close | `t + 1` | `close[t + 1]` |
| V3 next-open | `t + 1` | `open[t + 1]` |

For a V3 buy stop with trigger 100 and next bar `open=103`, the fill reference
is 103 before buy-side slippage. For a V3 buy limit 100 and next bar
`open=97`, the fill reference is 97. These examples lock gap semantics without
assuming a hidden tick path.

## Effective Timestamp Rule

`event_timestamp_ns` is when an observation, command, funding event, or fill
is recorded. `effective_timestamp_ns` is when its account mutation becomes
eligible. They may be equal for close-boundary funding and different for
next-bar orders. Both are mandatory in Canonical Trace V2.

## Matching Frontier And Fill Reporting

After effective commands, matching starts from the active priority snapshot.
Children activated by a fill join the tail after already-eligible peers, in
stable creation order. The phase continues until that finite frontier drains;
slot placement before the parent cannot delay an otherwise eligible child.
OCO cancellation covers both active and waiting pending siblings. A canceled
waiting sibling must not reactivate after a later parent fill. This is generic
command priority, not an automatically imposed stop-first bracket policy.

Static V2/V3 public fills and compact fill ledgers follow actual FILL-event
order. Per-command terminal reports remain in command order. Missing, duplicate
or inconsistent event coverage is an error, not permission to guess same-bar
sequence. V1 without lifecycle events uses stable fill-bar order with its
existing same-bar command priority. Static diagnostic matching scans include
frontier construction and queue visits; those counts are not a speedup claim.

The candidate correction and its exact source qualification are documented in
[the matching-frontier report](../upgrades/q121-16/EVENT_MATCHING_FRONTIER_REPORT.md).
These rules do not infer an observed intrabar path. Market-parent controls do
not certify protection following an intrabar limit/stop parent, historical
late attachment, or retained stop-limit ambiguity history; those additional
acceptance items remain explicit before release. They also do not certify OKX
venue behavior or replace a separately versioned higher-fidelity contract.

The machine-readable companion is
[`contracts/v1_1_correctness_contract.json`](../../contracts/v1_1_correctness_contract.json).
