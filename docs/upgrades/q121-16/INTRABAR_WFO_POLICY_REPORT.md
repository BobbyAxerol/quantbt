# Intrabar Multi-TP WFO Policy Qualification

19 November 2026 UTC. Baseline `304a916`. **BOUNDED_TRANSPORT_QUALIFIED;
FULL_P0_P3_AND_Q121_16_7_16_8_OPEN**.
[Admission](INTRABAR_WFO_POLICY_ADMISSION.md) /
[machine index](intrabar_wfo_policy_result.json) /
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3) /
[public usage](../../meta_selection/EXECUTION_WFO.md#opt-in-multi-tp-windows).

## Confirmed Gap And Implementation

A zero-account diagnostic reproduced the actual constructor rejection:
`WfoExecutionWindow` could not carry the typed target plan already supported
by the Rust intrabar owner. The additive V2 window now carries that plan through
exact slicing, stitching, final assembly and the existing execution adapter.
Two focused pure modules own row/schema checks and explicit policy admission;
no new endpoint, financial simulator, Rust change or native wheel build.

Legacy V1/None paths keep their defaults. Opt-in requires the explicit Rust
chronological post-entry-fee endpoint and a versioned policy marker. Unsupported
backend, schema, mixed-width/window and scalar-TP collisions reject. Strict
normalization retains signed entry magnitude instead of replacing quantity8
with a default quantity1. Inactive scalar-TP padding remains NaN, not zero.
The policy marker binds existing meta-history compatibility; it does not make
old scalar training outcomes valid multi-TP labels.

## Actual Clinical Accounting

All controls use the existing native account, initial capital1,000, leverage2,
one-way fee0.001, unit/tick1 and explicit chronological OLHC timing. Four targets
take one lot each from actual entry8; the remaining four lots are a protected
runner. Later fold target rows are deliberately different.

| Control | Final Equity | Funding Paid | Actual Fills | Meaning |
|---|---:|---:|---:|---|
| Held campaign/audit | 1,128.270 | 0 | 6 | Four targets plus runner; later fold cannot reprice it |
| Held campaign/minimal | 1,128.270 | 0 | 6 count only | Same accounting, no fabricated retained fill ledger |
| Funding across fold | 1,121.670 | 6.600 | 6 | Settlement uses the six lots actually left after TP2 |
| Future target mutation | 1,128.270 | 0 | 6 | Changed inactive future rows cannot alter the held campaign |
| New campaign after fold | 1,152.644 | 0 | 12 | New entry uses the new target plan |
| Pending entry at boundary | 1,103.215 | 0 | 5 | Next-open fill uses the original signal row's plan |
| Same-session quota | 1,128.270 | 0 | 6 | Fold transition does not reset the entry quota |

Literal net/cost/episode reconciliation, target order, quantities and full saved
account readback pass. Total exits never exceed actual entry. The baseline has
gross realized130 and fees1.73. Minimal retention preserves count6 but no
fill rows; only admitted audit facts support closed-episode reporting.

## Public WFO Software Controls

Same synthetic daily input January--April2021, capital1,000 and frozen execution
policy. Each study pre-enqueues `distance=1,2`; a finite software panel, not a
comparison of TPE's discovery ability. Meta is off to isolate transport.

| Control | Schedule | Proposal Slots | Native Accounts | Final Equity | Fills |
|---|---|---:|---:|---:|---:|
| Mode4 | Two monthly folds, rolling59D | 4 | 11 | 917.260187 | 20 |
| Mode5 | One full-sample/global calibration | 2 | 5 | 825.363187 | 37 |
| Mode4 future-price mutation | Same two monthly folds | 4 | 11 | 894.631242 | 21 |

Mode4 chooses `distance=2` in both folds. Mode5 keeps a single global dict.
Changed OHLC from1March cannot change the first fold's exact IS pool, objective
or selection. Its forward outcomes may and do change. The full final native
account, not concatenated diagnostic equity, owns fills/costs and reconciles
with net completed episodes.

**Do not compare the table's equity as relative Mode4/Mode5 performance:**
Mode4 deploys only in its OOS months; Mode5 calibrates/executes on the full
sample. This panel is intentionally too small for alpha economics, adequate
search, arbitrary-user-strategy causality or mature Ridge qualification.

## Custody, Recovery And Test Scope

There are **34 new native accounts:7 clinical+27 WFO**, **10 proposal slots**,
zero old-account/old-study reruns and zero builds. Complete native/public outputs
are stored before financial assertions. Native caps remain256arrays/256KiB
header/4MiB; public cap2MiB. Full overflow would be retained then fail, not truncate.
Exact9cea3280native wheel/RECORD/source/origin/capability is reused.

Current pure qualification is135 production/legacy-window nodes,7 recorder and
6 fixture/protocol nodes,148 distinct total; reruns are not summed. Independent
static review found no concrete transport/quantity/history defect. Architecture
and all saved clinical/WFO audits pass. These do not certify the entire package.

All original failures and costs remain: exact source-history recovery initially
missed an added import; clinical header capture refused a valid infinite metric;
public Mode4 pickle capture refused readonly mapping metadata; its first cold
study adapter lacked `get_trials`; Mode5 assertion incorrectly expected two
monthly folds rather than one full-sample window. These are harness errors,
not rewritten successful receipts or ignored financial failures.

Header nonfinite floats now retain IEEE754 bits; readonly mapping capture keeps
its actual type. The first clinical public result and Mode4 public result are
**cold-derived**, not original returned-packet certificates. Mode4 reconstruction
consumes saved trials without an optimizer/sampler or ask/tell, validates every
exact request fingerprint/options and returns only the11saved native outputs;
native execute is never called. Its first partial cold attempt also remains.
Mode5's complete original public/native packets are cold-audited after the
correct one-window assertion. Neither account nor optimizer is rerun.

Exact source versions/preimages, host ownership, two protected hash passes,
inactive scratch cleanup and measured resources are in the machine index.
Pylance PID2814313 had exited before checking; no signal was sent and no other
service/kernel was stopped. Next native use needs fresh staging after cleanup.

## Remaining Work

This closes the bounded multi-TP WFO transport gap, not full P0--P3, venue-native
protection semantics, newly qualified mature meta, modern Mode5 diagnostic/
selector superiority, current whole-WFO performance/soak or final installed
artifacts. Existing mandatory16.7/16.8 gates remain; no CI/push/release/default
promotion is authorized by this result. OHLC declared-path correctness is not
an observed exchange queue, latency or liquidation model.
