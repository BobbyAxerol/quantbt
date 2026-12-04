# Current Public Funded Outcomes: Control Admission

22 November 2026 UTC, baseline `f44d411`, existing Q121-16.7 EXM-04/05/06.
Authority is the [completion contract](COMPLETION_EXECUTION_CONTRACT.md), with
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[source qualification](FINANCIAL_FUNDED_SOURCE_INTEGRATION_REPORT.md),
[architecture](../../architecture/execution-plan.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). This is not a new phase or a release grant.

## Gap And Fixed Prospective Roster

Source2229/cold-five-report equality/publisher76/custody are complete. None is a
current funded public/native execution witness. Register eight new tiny controls
on the changed funded path, not repeats of completed no-funding accounts or any
optimizer/study. Opening is flat; one account, one Linear instrument/native
currency, exact counts, original fills and no external capital flows or debt.

For static controls, opening cash is 1,000 native currency units, quantum0.01,
quantity quantum1 and multiplier1. Unless stated otherwise, fills are buy2 at100
at10 and sell2 at110 at20, with signed fees0.03/0.05; observation closes at50.
Funding reference100 and rate0.001 are explicit synthetic model inputs, not
venue calibration or a real funding tape. Entitlement request999 is deliberately
different from actual lots; it cannot control eligible exposure.

| ID | Native Inputs / Funding | Literal Expected Result |
|---|---|---|
| H01 | Long2 entitled at15, payment at18 | Gross20, fee0.08, funding-0.20, net19.72; one closed winner |
| H02 | Short2 at100 then close at90; entitlement15/payment18 | Gross20, fee0.08, funding+0.20, net20.12; one closed winner |
| H03 | Buy3 at100 then sell1 at112; entitlement15/payment18 on actual3 | Gross12, fee0.05, funding-0.30; cash delta11.65, two lots still open; zero closed episodes / undefined win rate |
| H04 | H01 entitlement; reopen short1 at100 at30 with fee0.01; payment40 | Earlier closed long net19.72, later open short realized-0.01 and funding0; whole cash delta19.71 |
| H05 | Entitlement exactly at first entry10; payment15 | Funding-before-fill eligible0, explicit paid funding0; trade net19.92; no fabricated missing expense |
| H06 | Same ordinary order recipe as qualified F04, new funding event7/payment8 on actual long3 | Opening20,000; gross-15, fee0.06, funding-0.30, net-15.36; one closed loser, reservations discharged |
| H07 | H01 payment18, correction26 to rate0.002/revision1 | Final native paid funding-0.40, cash/trade net19.52; do not sum original and final values |
| H08 | H01 entitlement15 but no payment through closing50 | Native cash trade net19.92 remains retained; funded report unavailable with reason, not funding0 or a complete closed population |

H06 uses the existing modeled ordinary-order/margin/fee contract, not a new
book or venue profile. H04 marks the residual short at100; H03 marks at112.
H07 certifies final as-of payment state only, not missing correction-event target
lineage. No carry-in, action-completion, fill-correction, mixed-product/FX-NAV or
economic superiority claim follows from these sparse controls.

## Implementation And Gates Before Native

Implement detached typed builders, literal independent expected-count/report
oracle, lossless writer, complete readback and negative tests. Reuse the already
qualified capture/codec/guard contracts, not a shadow account or guessed source
IDs. Source-only tests must prohibit native/account/JIT/optimizer execution.
Seal all writers and exact source/request/oracle identities before testing.
Verify input units/clocks/ordering, flat opening, finite capacities, output/whole
queue bounds and accounting expectations before staging.

Only after source/negative/architecture gates PASS, fresh-stage the exact existing
native wheel842aa2c9... and ELF04b4bc04..., check RECORD/hash/origin/API0.4/ABI0.5,
27 ordered capabilities and zero-account input handshake on every request.
No Rust or core distribution build is admitted here. If source/artifact identity
does not match, stop and register a separate remedy; do not silently use another
wheel or install into the main environment.

Use the actual public endpoint route for static replay and ordinary orders,
with original before/after binding. Persist debit, complete native facts, typed
metadata and original public report before oracle assertions. Keep raw monetary
facts distinct from report projection. Verify every operation/posting/fee,
position, funding entitlement/payment, native cash and per-episode net; check
public summary/full-report, exact JSON round trip, immutable source transport,
getter ownership, original-source invalidation and free adaptation rejection.
No reporting call may execute another account. Cold recovery reuses saved
packets; it never manufactures an original before witness.

Each H01-H08 is admitted once, at most eight financial invocations total.
Unknown failures preserve original exception/owner/full capture and stop. No
automatic account replacement/retry, clipped output or missing-value zero. A
diagnosed successor must first identify actual remaining invocations and source
invalidation under the completion contract. Successful accounts are not rerun.

## Resource And Exit Contract

Lane `.maturin/q121-16-7/attempt-001/financial-funded-public-controls-01`.
Fresh wall grant120minutes starts with first implementation action, never reset.
Total commands1,800seconds including all FAILs/preparation: source<=600,
native/staging<=600, publisher<=180, host custody<=360; commands<=120 except
bounded custody360. One worker/numeric thread; source RSS512MiB/runtime2GiB,
RAM available512MiB, scratch256MiB, retained96+16MiB, inodes10000, disk>=5GiB
plus whole remaining peak. Register concrete runtime/output forecasts from the
fixed inputs before launch; past tiny-control timing is not a speedup claim.

Native caps stay256arrays/256KiBheader/4MiB; financial JSON256KiB/public2MiB.
Full audit drain remains lossless and bounded separately, with every chunk and
invalid/error field kept. Do not drop audit or raise caps to force admission.
No optimizer/fit/JIT/network/private alpha/CI/push/release/default promotion.

Exit needs all eight explicit dispositions, complete cold accounting/report
reconciliation, current source and exact-native identities, failure-inclusive
work ledger, two inherited hash passes, two host PID/FD/maps checks, exact
ignored inactive scratch cleanup, report/index and local commit. Keep all older
FAILs, five valid no-funding controls, carry-in A09, artifacts and post-custody
validations. Wider correction/action/R04/R05/16.7 and final16.8 remain OPEN.
