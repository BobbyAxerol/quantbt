# Funded Trace Population: Source Qualification

22 November 2026 UTC, Q121-16.7 EXM-04/05/06. Source gate qualified; **new native
binary and current public funded-order proof remain NOT_RUN**. This report is
not Q121-16.7/16.8 or release acceptance.

[Admission](FINANCIAL_FUNDED_TRACE_COUNT_REPAIR_ADMISSION.md) |
[Machine-readable result](financial_funded_trace_count_source_result.json) |
[Plan](../../../upgrade/implement.md#q121-16-7).

## Actual Public Controls Before The Repair

Six original native financial invocations were consumed; no account was replayed.
All original raw packets, typed bindings, reports, errors and debits remain in
the preceding `financial-funded-public-controls-01` lane. H07/H08 are NOT_RUN.
Amounts below are native currency0 units, quantum0.01, not FX-normalized returns.
Static opening is1,000; H06 ordinary-order opening is20,000.

| Case | Gross / Fee / Funding Cash | Cash Change | Closed-Outcome Meaning |
|---|---|---|---|
|H01 long debit |20 /0.08 /-0.20 |19.72 |One closed winner, net19.72 |
|H02 short credit |20 /0.08 /+0.20 |20.12 |One closed winner, net20.12 |
|H03 partial exit |12 /0.05 /-0.30 |11.65 |Two lots remain; zero closed episodes, win rate undefined; open realized net11.65 |
|H04 delayed payment |20 /0.09 /-0.20 |19.71 |Earlier closed long net19.72; reopened short realized-0.01 gets no old funding |
|H05 equal-time entitlement |20 /0.08 /0 |19.92 |Funding-before-fill eligible0 is explicitly paid-zero, not missing cost |
|H06 ordinary orders |-15 /0.06 /-0.30 |-15.36 |Native terminal19,984.64 and cash/position checks agree; funded report UNAVAILABLE because dispatch count differs from trace population |
|H07 payment correction |NOT_RUN |NOT_RUN |Original prospective recipe retained; no conclusion |
|H08 unpaid entitlement |NOT_RUN |NOT_RUN |Original prospective recipe retained; no conclusion |

H03 completed financially but the harness first equated paid funding with no
open obligations. Cold recovery corrected only that oracle, retained the FAIL,
and validated the original saved binding/pages/source without replay. Its live
native getter checks did not run; that scope is explicit and exact getter-class
proof is reused from H01/H02. H06 is a separate real compatibility defect, not
another harmless oracle error. Five available reports do not make eight PASS.

These are tiny synthetic software controls, not alpha performance, real venue
calibration or independent out-of-sample economic evidence. Win rate is over
closed position episodes with net recorded costs; it is not bar win rate or
economic-action completion.

## Defect And Narrow Repair

Native order dispatch increments `CarryReportV1.visited` but does not append a
nine-column carry row. H06 therefore retains total dispatch18 and two funding
rows. Old `_chronology()` conflated these populations and failed closed. The
saved H06 report remains unavailable and is not retrospectively relabeled.

The native output now authors a readonly `carry_trace_rows_v1` count from the
retained native report **before** flattening/export, advertised separately as
`financial_carry_trace_rows_v1`. Legacy `carry_visited` and financial/account
execution remain unchanged. Python uses the explicit counter, requires exact
integer0<=rows<=total, and retains all readonly/int64/nine-column/boundary/size
checks. If the getter is absent, the old strict path remains; mixed old outputs
are still unavailable, never certified from array length alone.

The new capability is opt-in at the existing versioned handshake; older readers
must reject a request requiring it. Defaults, API0.4/ABI0.5, candidate versions,
sampler/Ridge/objectives, fees, entitlement ordering and accounting are unchanged.
No new account engine or shadow funding calculation was added.

## Executed Source Evidence

| Gate | Current Distinct PASS |
|---|---:|
|New trace population, invalid counters, unchanged source/money, old-reader rejection |20 |
|Funded reporting/projection/funding attribution |364 |
|Static reporting/binding/pages/projection |805 |
|Order reporting/projection/shared outcomes |202 |
|Typed transport/feature roots/additive native source guards |598 |
|Total source nodes |**1,989** |
|Separate pure custody-negative tests |8 |

Architecture PASS on this production source. Native imports, new accounts,
builds, optimizer proposals and JIT compiles in this repair lane: **0**. One new
Rust library witness is authored, NOT_RUN; the existing native descriptor test
is updated for28capabilities, also NOT_RUN here. Source doubles are not native
execution witnesses. The preceding142test control qualification is historical
at its own source cutoff, not additional current nodes in the1,989total.

Boundary qualification retained6PASS/1FAIL when the old exact-source assertion
detected the declared new field. Its successor subtracts exactly the three
registered additions once each, preserving complete legacy source equality.
All598boundary nodes were requalified; the six overlaps are not counted again.
Original failures and all command/preparation costs are retained.

## Custody And Limits

Evidence root:
`.maturin/q121-16-7/attempt-001/financial-funded-trace-count-source-01`.
The machine-readable result requires `final-custody.json`: two complete inherited
hash/stat passes, host PID/FD/maps checks and exact nofollow scratch cleanup.
Only this source scratch and the stopped preceding consumer scratch are
disposable. Original six accounts, all errors/logs, artifacts, private inputs,
active environments and offline dependencies are protected. Actual free-byte
change is in that receipt, not a directory-size saving claim.

Retained32->40MiB was registered before custody for per-node evidence and pin
manifests; RSS/output/method/time limits were not relaxed. The initial plan
preimage and one private harness transition were reconstructed from sealed
hashes, explicitly not live pre-edit/stat captures. Existing production/Rust/
test edits have genuine preimages; an older genuine plan image and exact
paragraph checks preserve the owner's unrelated hunk.

## Next Required Work

Execute the new Rust witness and affected native/descriptor tests, build one
exact wheel under a separate written admission, and verify new getter/capability/
RECORD/origin/ownership. Then admit only missing or invalidated public controls;
do not replay successful static accounts or completed research optimizers.
H06's old packet has no new counter: never fabricate one on saved output.
H07/H08 and current funded-order qualification remain open. Wider correction,
carry-in/action authority, R04/R05, remaining16.7 and final16.8 still need their
registered evidence. No CI/push/release/default promotion is authorized here.
