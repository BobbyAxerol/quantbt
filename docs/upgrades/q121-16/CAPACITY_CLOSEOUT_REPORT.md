# Continuing liquidation with declared candle capacity

27 November2026UTC. [Admission](CAPACITY_CLOSEOUT_ADMISSION.md),
[ADR](../../adr/ADR-Q121-024-capacity-closeout.md),
[machine result](capacity_closeout_result.json). Acceptance requires the final
`capacity-closeout-24/exit-custody.json`; installed verification alone does not
close cleanup or the full requested program. NoCI/release/push/default promotion.

## Correctness changes

The original shared capacity helper could grant quantity1 from capacity
0.9999999999999 and lot step1. Both Python and actual Rust helper reproductions
are retained. The repair bounds representation noise by eight ULPs and a small
fraction of one lot, preserves the0.3/0.1decimal-grid case, refuses unrepresentable
quantized counts, and validates shared spending before cash, inventory or journal
mutation. Step0 keeps its explicitly continuous quantity model.

Explicit `LiquidationCloseoutV2` extends the existing Python/Rust V4/V5 linear
perpetual owner with mandatory reductions under `CandleFillCapacityV1`. At the
first maintenance breach it retires ordinary orders and latches an obligation.
Ordinary and forced fills spend one actual bar/symbol capacity budget. Zero
capacity means no fill. Unfilled inventory retains marks, funding and negative
equity. Price recovery does not resume trading. Only actual flat inventory permits
a once-only, separately attributed insolvency credit; positive residual is kept.
A completed simulation horizon can retain a pending obligation and open inventory.

The same committed-fill path owns normal and forced executions. There is no
report-time account execution. Native step/outcome V2 descriptors, full calendars,
actual system-order witnesses, committed facts and common accounting/episode
reducers preserve the original authority. Unknown packet fields, wrong units,
future order clocks, forged trigger inventory, premature credit and lost rows
refuse certification. A new latched-command rejection14 initially exceeded a
validator bound; its failed unit prefix is retained and the V2-only bound repaired.

## Independent controls and observed work

| Case | Required result |
|---|---|
|Long2@100, capital30; partial exits85/75|Gross−40, fees1.6, funding0.75, raw cash−12.35, separate credit12.35; final0|
|Horizon ends after the first partial exit|Position1, equity−11.6, credit0, closed trades0; pending is not a settled action|
|Entry and mandatory exit share capacity3|First exit at850/9, next85; final positive residual7.65, no credit|
|Short partial exits115/125|Funding credit1.25, fees2.4, raw−11.15, separate credit11.15|
|Recovery to120 with zero new capacity|Inventory2 and equity70 remain pending; later ordinary command is rejected|
|Two symbols or strategy owners|Separate symbol budgets and correct actual owner reductions/costs; no phantom hedge account|
|Near-lot limit, V4/V5|No eligible lot means no entry or derived TP/SL fill|
|Owned TP first / SL first, capacity1|Partial protection persists; next actual exit94/106; net−1/+1 respectively|
|One-way fee1% plus slippage1%|Actual fills101/84.15/74.25; total fees5.188, raw−8.788; no double fee|
|Isolated and cross requested together|Two isolated physical accounts finish8.5each; pooled cross finishes0 under its own budget and funding|

2488pure nodes/source and each installed target PASS (105new), architecture PASS.
Native990engine+166execution+47product+6recorded+12session-safety tests and FFI
check PASS. New internal execution qualification covers21logical variants,
24instance intents and58known fills including one retained failed prefix;
full native regression is separate additional unit-fixture work, not a public
account count. Immutable-request durable cuts at first breach/first partial are
unit-qualified, not general public or arbitrary-append restore certification.

Forty public calls execute48physical accounts (18Python,30native), with120known
fills. Thirty-nine public returns contain47accounts/117fills. One native account
completed all four steps/three fills before the observer tried to pickle a
projection containing a Python module. Its original FAIL, four typed native
steps and empty failed capture files remain. Cold reading proves its fills,
fees, funding, positions, equity and final credit. Its original public return
and native outcome header are missing; automatic closed outcomes for that
account are **not** accepted. It is never replayed or relabeled a full PASS.
The observer now saves raw native getters first and serializable fields
individually. Other preflight/reader/registry failures remain in the work ledger.

Each current source/wheel/sdist reader denies native imports and financial
execution. It verifies39returns/47accounts plus the separate failed-capture
cash/fill witness;52old action views, six joined funded/corrected histories,
six prior guarded foreign-action books and12observed-FX views remain unchanged.
1443original paths are preserved (1149inherited+294new). All inherited unknown
prefixes and the earlier missing raw complete book remain. Zero successful
public accounts were replayed; no new Nautilus account or research study ran.

## Current artifacts, usage and boundaries

734core wheel and sdist-derived wheel SHA256
`e6e9d63420065dc9cd7a3a2b43f1000ffdb43c34ecb03f1a20db6a9c1e071174`;
sdist `369375699d6c5eea81ba97d2bded98b8e03255815f204254127b6a23495cc845`.
Native12local CPython3.12/Linux wheel
`ce45c9405982c266b7a4bb07646c7bfad1bdc7236b6ac64956f3dfdaefa69629`,
ELF `6a2aaba36688b0362e0014e5fea0d1042749ec8b8b164fc84558ee3453ca2deb`;
514Rust inputs are sealed. Exact paths are in the machine result. One offline
native producer, one core producer and one sdist-wheel rebuild; two isolated
current consumers. An initial core-build guard failed before any producer ran.

Select `AccountConfig(..., liquidation_execution=LiquidationCloseoutV2(...))`,
an explicit V4/V5 chronology with `CandleFillCapacityV1`, and
`report_level="audit", audit_sink="memory"` on existing `QuantBTEndpoint.orders`.
Python and descriptor-qualified Rust are supported. Earlier native wheels
refuse V2 before owner work. Source checkout changes do not install a new native
binary into a shared environment. Use the certified matching artifact pair.

The [request example](capacity_closeout_example.py) prepares the first long
control without running finance. Call `endpoint, inputs = prepare_request()`;
`endpoint.simulate(**inputs)` executes it when explicitly requested. Expected
actual fills are buy2@100, sell1@85 and sell1@75; the table above gives costs,
funding and separate credit. Selecting `native_backend="rust"` requires native12.

This qualification covers static orders and linear perpetuals under declared
OHLC/OLHC and exogenous capacity. The capacity budget belongs to each physical
account; isolated/cross comparison runs do not share one observed market book.
V2 callback/frontier and conditional-portfolio routes refuse pending qualification.
V1 full-quantity behavior, frozen V2/V3/DCA reproduction, ordinary close-target
portfolio semantics and opt-in Nautilus owned-stop scope remain distinct.
General venue margin, partial/async/FX/hedge combinations, shared package outcome,
general imported/corrected/funding ownership and arbitrary append/durable restore
remain required. The full requested program is **not** accepted, and finite
regression cannot establish absence of every possible matching error.

Two full inherited protected SHA reads and host PID/FD/maps review gate exact
inactive scratch, superseded23sites and temporary native-only24site retirement.
Keep current24sites,06dependency, all exact artifacts/raw/FAILs/source/private
strategies/offline cache and the protected Codex archive. Final receipts report
actual reclaimed bytes and the local commit. The next audit also checks requested
quantity rounding in Nautilus/portfolio and whether unsupported OMS/margin
declarations can be silently ignored; these are pending investigations, not PASS.
