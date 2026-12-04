# Q121-08 - Phase Report

## Status And Scope

Status: **PHASE_REVIEW_READY / LOCAL_SCOPED_PASS**. Source/tests, terminal host
cleanup and final evidence reconciliation qualify the declared order contract.
This is not installed, remote, venue or release qualification. No default,
version, alpha, optimizer, service or public distribution was changed.

## Baseline And Authority

Approved07 base: `0a05b27`; implementation branch:
`feat/v1.2.1-economics-apf`. Coherent source commits and unchanged protections are
recorded in the [journal](work-journal.md). The unrelated historical plan-line
edit remains in the working tree and is excluded from our commits.

One existing `CarrySession` owns the financial account, order arena/indexes and
causal scheduler. The existing feedback FFI wrapper hosts either that owner or
legacy `FullSession`, never two parallel books. Static scheduled orders use one
native batch; arbitrary strategy callbacks remain Python. No report replays
execution or invents account returns from terminal NAV.

The exact local CPython3.12 v7 candidate has:

- Wheel SHA256: `f86c3b30f8418286e32063878dcd90aeca38814f8a9485e60b06997d62b7f9b7`.
- Extension SHA256: `7eb20f04ced116e385a4d5bab1e6e865e24b2b28fe16974b79831afbc350642c`.
- Rust build/test manifest SHA256:
  `fb628af355df55ec57ed8e9a5e6deb693b7eba4be1b202864e1a60dbcf713c2e`.

Core1.2.0/native0.4.3 filenames are private candidate identities, NOT capabilities
of published0.4.3. The future1.2.1/0.4.4 pair and API0.4/coreABI0.5 are unchanged.
The wheel is locally built, not portable-manylinux/release certified.

## Planned Versus Actual

| Work Package | Implemented And Verified | Boundary |
|---|---|---|
| W01 state/identity | Orthogonal lifecycle/pending state, exact identities, accepted demand and invalid transition guards | Not an invented venue profile |
| W02 size/budget | Lots/quote units, total amend, original/revised targets, cumulative/correction and dust; native fees and conservative split reservations | Working/quote/nonlatest recorded corrections reject |
| W03 TIF/constraints | GTC/IOC/FOK/GTD, post/reduce-only, price/lot/risk constraints and one-order FOK noncommit | Independent FOK orders are not an atomic package |
| W04 races | Effective cancel/amend, late fills, repeated source facts and failed/rejected actions | Detailed book queue remains09 |
| W05 feedback | Real order/account effects delivered at receipt; masked overtaking acknowledgement quantities; callback staging/failure | Received knowledge is not instantaneous venue state |
| W06 public routes | Actual financial static/callback; explicit Python/Rust legacy controls; existing R1/sparse/intrabar overlap | Not every new financial/TIF shape on old bar routes |

The [combination matrix](order_combination_matrix.json),
[public contract](public-order-contract.md),
[effective rules](effective-rule-contract.md) and
[compatibility notes](compatibility_notes.md) specify the supported scope.

## Equations, Clocks And Changes

Quote trade-notional100 plus fees differs from total quote debit limited100.
Base/third-currency fees retain native units. Anticipated rebates cannot finance
admission. Reservations bound possible per-fill fee AND principal rounding;
actual cash still rounds at each actual fill under the frozen policy.

FOK checks the original accepted demand, not a reduce-only clipped surrogate.
New modeled matches occur at the exchange-known frontier, not an older source
observation timestamp. Authoritative recorded executions retain supplied actual
times. Delayed definitions retain source effective/available provenance while
new cancellation executes at actual activation. Client visibility follows
receipt independently.

Fee tiers use committed modeled volume in one declared account/quote unit;
crossing fills use the old tier, later fills the new one. Effective/available
schedule clocks both matter. Definitions support explicit cancel-all and stable
identities/canonical price encoding; tick multiples may change without rebasing
all historical prices. Unsupported rebase/revalidation profiles reject.

## Tests And First Divergence

Final affected Python suite: **672 passed,0 skipped**, including public actual
routes, legacy Python/Rust, financial04/carry05/product06/risk07, R1/sparse,
intrabar, OS-lock and cost-reporting controls. Final native set: **268 passed,0
failed/ignored** (251 library plus17 coupled integration cases). Historical
overlapping sets are not added to these counts.

Receipts live under `.maturin/q121-08/attempt-001/`:

- `final-public-regression-008`: JUnit and exact source pins; log SHA256
  `b007ff1a1116e13fdba81ccb0258d8ac69e72dbe4fb2f3d1a3ae930166df8335`.
- `rust-model-clock-closure-001`: native targets and exact source pins; log
  SHA256 `bcacb3ce367af1f08c63e3e3d996ab256679412a49f7a8104fbd216ad9a66623`.
- `final-order-evidence-001`: four actual tiny public traces plus interpretation
  of the immutable cost measurements. No new optimizer/private study.

The latest public suite takes8.11s pytest/13.00s wrapper; native compilation plus
tests55.17s. Counts describe executed cases, not independent market experiments.

| Reproduced Divergence | Correction And Final Evidence |
|---|---|
| FOK reduced demand/fallback parent activation; autonomous cancellation cold status | Whole original demand and actual FIRST/FULL controls; legacy contracts kept versioned |
| Aggregate fee reserve6, split fills cost10 | Exact-lattice upward reserve bound; actual fee rounding unchanged, partition oracle |
| Replaced liquidity ID restored budget; same-time later-microstep retry minted fill | Immutable source identity plus explicit retry no-op; actual source and repeated outer event dedup preserved |
| Definition10/available20 canceled an order accepted15 at10 | Cancellation20, source definition10/20 retained |
| Spot2 lots at1.5 reserved3, two fills required4 | Split principal reservation4; cash3 admission rejects |
| Source opportunity10/available12 tried filling an order accepted11 at10 | New modeled execution12/receipt14 |

Failed reproductions, invalid fixture attempts and measurement-driver failures
remain immutable. One command exited0 while selecting0 tests: excluded from
test evidence, not a passing oracle. The final JSON indexes all such receipts.

## Actual Golden Outcomes

Guide39.2 public callback: primary requested10BASE, actual3 at10s. At11s the
client knows0; at12s it requests a hedge of3, not10. Hedge fills2 at16s;
cancel requested20/effective24 still permits late0.5 at22. Receipt26 leads to
replacement0.5 filled28. Actual residual integrates to **27BASE-seconds**;
primary completion is **30%**, not100%; final residual0 and NAV20,000.

Fee trace: native fee counts `[300,-20,10]` at currency quantum0.01, committed
quote count55,000, NAV19,997.10. Definition trace: old demand canceled, off-grid
command rejected, one new actual fill at100.00, no duplicate renamed inventory,
NAV20,100 including the pre-existing BASE asset. FOK1,000 versus999 eligible lots:
zero fills, no reservation or fee/volume credit, NAV20,000.

Non-order income/funding facts are also tested: actual cash at10, unknown to the
client until12; zero order fills does not mean zero NAV change. Score/compact
omission is explicit and never reported as zero activity.

## Economics And Interpretation

These are deterministic monetary/lifecycle/causality proofs. They do not measure
alpha edge, venue hidden priority, calibrated impact or profit potential. No
economic positivity gate was substituted for correctness.

## Performance And Resources

Current public control:513 hourly bars,16 actual fills, capital20,000, leverage3,
fee0.0004, slippage0, fundingoff, v3-next-open. Warm3/measure20, fresh strategy
each run,513 callbacks verified. Imports excluded; lowering, execution and
adaptation included. Equity/accepted positions/fees/funding/margin/turnover match.

| Same Current Fixture | Python p50/p95 ms | Rust p50/p95 ms | Interpretation |
|---|---|---|---|
| Static/audit | 233.22/257.86 | 194.89/249.05 | Rust p50 ratio0.836 on this cell |
| Callback/audit | 78.87/106.11 | 139.57/209.13 | Rust p50 ratio1.770, slower |
| Callback/research | 62.99/89.23 | 106.80/132.87 | Rust p50 ratio1.696, slower |
| Static/research | 21.50/26.78 | 47.64/53.74 | NOT_COMPARABLE: Python0/Rust16 materialized fill rows |

This is neither an old/new speed claim nor WFO evidence. The earlier Q12103
performance NOT_MET remains assigned by the owner to13. It is not relabeled
PASS. The unmatched cell has no speed ratio. Callback/clock projection work
still merits profiling; no financial or output data was dropped for speed.

One flocked owner, one numeric/Rust-test thread. Current build sampled tree RSS
925,290,496bytes; final public340,758,528; native tests862,752,768. Scratch is
within4GiB and retained evidence is about19MiB, below64MiB. Host cleanup checked147
PIDs and1,239 protected hashes, with no mismatch or busy owner. Actual free-space
recovery was1,092,784,128bytes, leaving15,897,530,368bytes and6,223,500 free inodes.
All15 delegates are closed. See [cleanup](../../maintenance/Q121_08_CLEANUP.md).

## Usability, Limitations And Next Evidence

The existing facade accepts explicit `accounting_backend="native_currency_v1"`
with `FinancialReplayRequest`/`OrderExecutionBundle`; mixed bar/account overrides
and missing native schemas fail before execution. No silent Python fallback.
See the runnable-shaped [public example](public-order-contract.md).

No known unresolved in-scope correctness finding remains after the final suites.
Depth/replenishment09, algorithms10, package/family11/12, optimization13 and
charts/installed/release15/16 remain distinct. Legacy QMS source certification
and two optional Nautilus validators stay explicitly non-PASS. No venue exact,
isolated/hedged account or full liquidation claim is inferred.

Rollback disables the new versioned request/profile, retaining old versioned
results and all financial facts. Review is by exact source manifests and closed
delegate records, not an assumption that every historical receipt certifies HEAD.
No push, CI, merge, tag, publication or automatic10 follows.

## Artifact Index

The strict `phase-report.json` indexes immutable command/log/source
hashes, candidate artifact, public binding, native traces, cost interpretation,
failures, zero-selected-test exclusions and cleanup. Generated trace copies use
small public fixtures only. Reproduction requires restoring the exact retained
wheel after the ignored candidate import scratch is cleaned; the project
environment and offline dependencies are not removed.

An initial cold report mistakenly classified six commands with both empty and
nonempty Rust targets as wholly zero-selected. Its exact original is retained
under `phase-report-attempt-001.json` in the ignored lane, SHA256
`d7061345e8d64f00d78b2d1b9ca08ca417a18bddb65b94f5e6d5e6cb29ba75ab`.
The current report excludes only the one genuinely zero-selected command;
nonempty historical targets retain their evidence. Final672/268 counts never
included those historical commands. This metadata-only correction changes the
cold report tool after cleanup; the explicit reconciliation verifies every
other protected file and all production source/artifacts unchanged.
