# Parent And Package Expected Traces

**PREPARED / NOT EXECUTED / NOT NATIVE CONFORMANCE.** Owner admission is
[SOURCE_TRACE_ADMISSION.md](SOURCE_TRACE_ADMISSION.md). Only the literal
[fixture](parent_package_expected_traces.json), this note and the independent
stdlib test module are owned here. No runtime changes, imports, tests, accounts,
builds, network calls or pilot were performed by this preparation worker.

## Literal Scope

The JSON contains 12 parent cells and six disjoint algorithm/package cells.
Every amount is a Decimal string; every clock is an integer nanosecond from
synthetic epoch zero. Openings, price/quantity units, zero fees, live and pending
commitments, physical versus received fills, expected balances and limitations
are explicit. Order aliases are local; disjoint closed namespace ranges are
declared. These are reference checkpoints, not new executable engine requests.

| Cells | Literal obligation | Historical reuse |
|---|---|---|
| P01 | Fill OCO, split TP4+6, stop waits for all10 committed lots | W01 Rust policy witness |
| P02 | TP2/4, stop6, stop fill3, late TP1, release only1 | W02 Rust policy witness |
| P03 | Trigger OCO, partial-TP rearm, cancel before stop fill | W03 Rust policy witness |
| P04/P05 | Stop rejection/expiry with TP4 still working | New combined tuples; adjacent W01/W02 only |
| P06 | Rejected sibling cancel retains TP2, stops policy | New combined tuple; source reason `KNOWN_CANCEL_REJECTED` |
| P07/P08 | Late slice fill versus exact cancel-effective boundary | W04/W05 public witnesses |
| P09 | Deadline, pending8, late fill, terminal remainder7 | W06 Rust policy witness |
| P10 | Only received partial entry3/10 is eligible | W07 public witness |
| P11/P12 | Terminal-partial versus full-fill-only activation | W08 public and W09 Rust witnesses |
| C01/C02 | Algorithm/package share depth and reference cash capacity | W13 has packages, not algorithm/package composition |
| C03 | Algorithm fill survives failed package transaction | W12 has independent order, not algorithm ownership |
| C04 | Algorithm plus modeled matched2/target5; retain3 | W11 matched-portion witness, not combined ATM-10 race |
| C05 | Algorithm plus primary3/10 and partial/late hedge | W10 package-only witness |
| C06 | Mandate change while opposite hedge cancel is pending | W10/W14 separate package witnesses; combined reversal unproven |

Fill OCO does not cancel a working TP merely because a stop triggers. Trigger
OCO does request cancellation at the selected trigger boundary, but cannot
borrow pending-cancel lots. A virtual guard, a trigger, a submitted stop and an
actual stop fill are different states. P04/P05 end immediately after the
terminal report, before another decision: they do not invent a no-retry policy.
Future retry/action-budget behavior must be observed directly. P06 preserves
still-executable leaves after rejected cancellation; it does not call them
successfully canceled or automatically repaired.

## Units And Modeling

C05's times10,16,22,28 are **nanoseconds**, not the seconds used in the guide's
illustration. Its physical residual integral is
`(3*6 + 1*6 + 0.5*6) / 1,000,000,000 = 0.000000027 BASE seconds`.
The historic package test explicitly uses the nanosecond interpretation too.
This fixture uses a0.5 BASE-equivalent H lattice, whereas the old public test
uses0.0001 lots. Changed opening amounts, lattice and command/receipt clocks
are modeled variants, not a claim to replay the identical historical request.

H is a signed linear position, not a spot wallet. Its principal cash exchange
is zero, mark equals entry, and fees/carry/UPL are zero assumptions. No derivative
margin, collateral, valuation-cache or full-account risk certificate follows.
Physical residual, client-known residual and projected commitment are separate.
Pending primary demand does not reduce actual residual or become a hedge fill.

Reservation columns are **reference encumbrances**, independently calculated
from supplied physical leaves and reserve prices. They are not predictions of
native ledger bucket placement. Native reserved/available records, risk limits,
admission and exact acceptance reasons need their own source-bound comparison.
All cells assume immediate settlement and zero fees. Nonzero spot base-fee
protection remains unsupported behind the existing guard; zero-fee arithmetic
does not lift it. Quote-fee, minimum-fee and revision tests remain distinct.

The JSON supplies events and checkpoints. The validator performs no matching,
policy scheduling, price discovery, order selection or account simulation.
It checks fill-ledger sums, reference reserves, quantity partitions, knowledge
cutoffs, pending cancels, matched ratios, shared capacity and residual arithmetic.
State prose describes the scoped expected obligation, not tested native status
or a lossless output-writer certificate.

## Evidence And Missing Runs

`sources` pins inspected files by SHA256 and one-based line spans; `witnesses`
names16 individual historical functions/parameter cases. `historical_receipts`
binds the old public JUnit and Rust logs, not just suite totals. The named
R10R/R10P/R11P/R11R records were inspected read-only. Historical policy or suite
evidence is not a new native execution on current source. Main's independent
lane-only cold audit must verify ignored receipt/JUnit/log custody; a fresh
checkout must not need those ignored files to run literal arithmetic tests.

Nine parent cells have a named reusable obligation witness. Three parent
combined-failure tuples and all six mixed composition tuples lack direct named
executed witnesses in the inspected evidence: G01..G09. These are **nine missing
tuples, not nine authorized runs**, and certainly not an automatic18-run grant.
The smallest executable request count is deliberately unknown until main binds
exact requests, current source/native identities, actual reserve/risk/output
oracles, feasible shared tapes and separate financial admission. Reuse can avoid
rerunning unchanged standalone obligations; it cannot certify new combinations.

ATM-07/08 reuse is specifically W15's two lanes x seven precommit stages and
W16's two postcommit lanes, not16 new prospective fault runs. Precommit restore
does not undo independently committed fills; postcommit poison/watermark and
durable-output behavior require separate scope. C03 arithmetic is not a fresh
full-state fingerprint, event-queue, RNG or writer-failure proof.

C04 only preserves matched-partial ratios and original remainder. A direct
parent cancellation/replacement race with atomic matched partials is still an
ATM-10 contract/control-ingress and executed-witness gap. No nonexistent package
replacement command is modeled. C06 gives a constrained mandate-change
obligation, not full close/reopen, old protective-child teardown or cost-basis
LEG-11 certification. Nested algorithm-owned package legs are not supported or
claimed by any cell. Observed data integration, venue-native RFQ, queue/impact/
latency calibration and empirical claims remain outside these synthetic traces.

## Verification Handoff

Main will seal the three files before execution. Registered stdlib command:

```sh
python -m unittest discover -s tests/liquidity_q121165 -p test_source_trace_expectations.py -v
```

The module imports only stdlib; no pytest, conftest, QuantBT import or ignored
receipt dependency. Positive literal checks and deliberate corrupted-trace
negatives are independent arithmetic, **not native conformance**. No skips are
used to hide ledger coverage. Metadata/custody tests belong to main's separate
lane audit. Tests were not run by this worker, including syntax/collection.

Read-only shell plus three additive file edits only; no scratch, deletion,
environment changes or commits. Preparation cap512MiB/600s/new retained8MiB
remains shared with main's lane. Existing dirty `upgrade/implement.md` and all
old receipts are preserved. Main owns final source seal, resource/custody audit,
test execution and terminal cleanup receipt.
