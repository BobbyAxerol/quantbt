# G01-G09 - Request, Ingress, Oracle And Output Admission

## 1. Authority And Status

12 November 2026 UTC; baseline `335dc69`. The owner approves **preparation**
of feasible requests, ingress, independent oracles and output admission. This
is not a financial/native execution grant. No production implementation,
QuantBT/native import, domain suite, staging, build, payload decode or network
is performed. Q121-16.5 stays OPEN; phase16.6 and release are not activated.

Read the [phase](../../../upgrade/implement.md#q121-16-5),
[guide08](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11),
[legs/atomic39](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-legs-atomic),
[causality40](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-40)
and [data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
The [prior reconciliation](COVERAGE_RECONCILIATION_REPORT.md) and original
[literal traces](parent_package_expected_traces.json) remain unchanged.

The [register](g_request_designs.json) is a **design manifest**, not a supported
financial JSON decoder or a serialized `FinancialExecutionRequestV1`. Public
typed constructors, exact source pins and independent source-based lowering
must still be qualified before it can become an executable sealed input.
No `DESIGN_READY` row means constructor, accounting, output or native PASS.

## 2. Public Ingress And Artifact Boundary

Use the existing public `QuantBTEndpoint.event_driven(input_mode="orders",
backend="rust", accounting_backend="native_currency_v1", profile="audit")`
and `.simulate(financial_request=...)`. Do not add an endpoint/engine, synthesize
a NAV path or nest an algorithm in a `PackageTrade`. The typed
`FinancialExecutionRequestV1` envelope, when used, must infer/require the
financial-account, order, algorithm, package and applicable risk/observation
capabilities before mutation. Legacy typed `FinancialReplayRequest` ingress
also remains supported; no untyped dict bypass.

Reuse core1.2.1/native0.4.4/API0.4/ABI0.5 qualification at exact wheel SHA256
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
No fresh installed/loaded-wheel certificate is issued here. Future execution
requires fresh isolated staging/origin/handshake after cold gates. Do not use
an old lifecycle source hash as a current pin: its approved FX change and later
build qualification are already reconciled in the predecessor report.

For mixed cases, algorithm policy1/task77 uses command/order closed ranges
`[10000,10032]`; package trade1 starts100000 and trade2 starts200000.
Each package retains its original `maximum_steps=256` and attempts4, or8 for
the hedge fixture. Therefore package command reservations end100292/200292
(hedge100296/200296), order reservations end100006/200006 (hedge100010/200010).
Scheduled cancel900000 is outside those command ranges; canceling a known
package-owned order is the existing explicit exception, not template replacement.
External event/source identities must be distinct as specified in the register.

## 3. Request And Reuse Register

| Gap | Design | Evidence reused; new obligation |
|---|---|---|
| G01/P04 | Exact tuple held; D01N natural price-band rejection variant specified | W01/W02; no arbitrary fault/report injection |
| G02/P05 | Failure-ingress held pending expiry contract | W02; accepted stop6 must really expire, not merely stay unfilled or be canceled |
| G03/P06 | Failure-ingress held pending rejected-cancel contract | W02; rejected sibling cancel must leave executable TP2 and received rejection |
| G04/C01 | D04 shared-liquidity design | W13 standalone package sharing; new algorithm/package contention |
| G05/C02 | D05 native-reservation design | W13; reference reserve is replaced by actual accepted-order/native bucket checks |
| G06/C03 | D06 algorithm-before-atomic-failure design | W12/W15/W16; committed fill must belong to an algorithm, not an independent plain order |
| G07/C04 | D07 modeled matched-partial design | W11; coexistence with disjoint algorithm, not full ATM-10 |
| G08/C05 | D08 partial/cancel/late-hedge design | W10; same account with factor-neutral disjoint algorithm |
| G09/C06 | D09 revised-mandate/cancel-pending design | W10/W14; opposite signed commitment under received mandate, not full LEG-11 |

Existing9parent obligation witnesses and W01-W16 are reused through the
authenticated predecessor selectors. No repeat of their Rust/public suites is
requested merely to raise counts. These are nine obligations, not nine runs.
G01-G03 need feasibility resolution below; six other designs need cold gates.
Distinct prefix terminal assertions may need additional requests, not a claim
that a terminal trace equals an independently obtained prefix report.

## 4. Concrete Mixed-Case Economics

All mixed fixtures use synthetic clocks in nanoseconds, account0, explicit
zero fees/slippage/carry/external flows, price quantum1 and currency/quantity
quantum0.0001 unless inherited position metadata states otherwise. Lots and
native currency counts are integers; base quantity = lots x0.0001. No historical
venue, profit, live execution or calibration claim follows. Tiny amounts test
arithmetic; they are not capital-adequacy or strategy-economic studies.

### D04 - Shared Depth

Opening quote1000000counts, both bases0; FX(1,2,1), no position instruments.
One visible-slicing algorithm buys6000lots at2, starts/submits2, deadline90,
maximum_actions32, cadence10, child6000, minimum1, no random/reference.
One concurrent package starts5/deadline90, buys6000lots of the same symbol
at2. A single synthetic taker opportunity at3 has10000lots, price2,
maximum_age100. Its identity and consumption are shared, never reissued as a
fresh budget for the second owner. Feedback/submit0, cancel2; final as_of100.

Expected fills: algorithm6000, package4000; aggregate10000, never12000.
Final quote980000counts/base10000counts, NAV100 quote units. Package original
requested6000 and unfilled2000 remain distinguishable from its actual4000.
Any deadline cancel must not erase those fills or resurrect consumed liquidity.

### D05 - Cash And Actual Reservation

Same units/prices/policies as D04, but opening quote20000counts and only one
6000-lot opportunity at10. Algorithm6000lots is accepted at2 before package
starts5. Before fill, its native quote reserve is12000, leaving8000 spendable;
the package's additional12000 cannot be funded by total wallet equity20000.
Require a rejection/insufficient-spendable witness with no ghost reserve/fill,
not a user-supplied reference capacity number. Final algorithm fill6000,
package0, quote8000/base6000counts, NAV2 quote units. Pure construction must
confirm the package's bounded abandonment path rather than invent a retry rule.
Financial observations at3/6/11 must expose accepted reserve/rejection/fill;
the actor/order state proof additionally uses typed orders/reports and its
actual event clocks. Grid history alone cannot supply algorithm actor state.

### D06 - Prior Algorithm Fill Survives Atomic Failure

Use the W12 `atomic_request(policy="sim_account_atomic", target=1)` design,
but replace the independent scheduled place with the slicing algorithm:
buy1lot symbol0 at10, starts/submits2. Public opportunity at5 has3lots;
second-leg symbol1 sell opportunity at5 has only2lots at8. Package starts10;
its requested+2/-3 cannot commit. Opening quote1000000counts, second base100;
FX(1,10,8). No private fault hook is needed: second-leg shortage is the
precommit business failure. Final quote999990, first base1, second base100;
NAV100.08. Exactly one financial fill belongs to algorithm task77.
Package legs commit0, no phantom package postings/reservations/source debit;
the prior algorithm fill and its consumed1lot remain. Reuse internal W15/W16
for their exact failure-stage/poison scope; D06 is not a new all-stage fault
fingerprint or writer-failure proof.

### D07 - Matched Portion, Not Full Parent

Use W11 `atomic_request(policy="modeled_native_spread", target=5, capacity=2,
prices=(10,8), net_limit=-4, net_price=-4)`, native locus and firm modeled
quote available5, expiry80, package starts10. Add the same1lot slicing buy
at2 with its own public opportunity at4/price10. FX(1,10,8); original openings.
Algorithm fill1 and matched package units2 produce first base5/second94,
quote999998counts and NAV100.08. Package target5 remains unchanged, matched2,
remaining3, quantity/lifecycle incomplete. Private quote consumption is2units;
public opportunity consumption is1lot, not a second source for the quote.
There is no public parent cancel/replace request here: full ATM-10 remains
contract/ingress-held, not covered by a child cancel or a changed immutable plan.

### D08/D09 - Actual Hedge And Mandate Frontiers

Inherit the complete pinned W10 `hedge_request(locus="client")`, including
its original risk profile, frame, factor, position definition, feedback2,
cancel4, original primary100000lots and opportunities10/16/22/28. Add symbol2
spot base2/quote0, price1, zero fee; algorithm buys10000lots at3 from its own
opportunity at4. The factor has `fx_d1=(0,1,0)`, so the extra base2 has zero
factor exposure but real cash/inventory/valuation. It must not accidentally
become a second primary or a derivative position.

Opening quote is explicitly1010000counts (101units), not the inherited1000000:
the primary's original ten-unit order reserves1000000 before the extra algorithm
can spend10000. A static reviewer caught that affordability conflict before
input sealing; no run/failed account is hidden. Preserve the original primary,
add only the explicit extra cash, and compare native buckets, not free equity.
Set as_of40, before deadline90, to keep the primary's real700000-count reserve
observable instead of confusing it with the later deadline release.

D08 expected terminal: quote700000counts (available0/reserved700000),
base1=30000, base2=10000, position0
lots=-30000; no principal exchange for the position, mark equals entry10.
NAV101; primary30% complete, hedge net3 units, actual residual0. Physical
residual integral stays27e-9 BASE-seconds; no conversion to27 seconds. Check
physical versus received versus projected rows, the cancel20/effective24 and
late22 fill, before accepting a final zero-residual assertion.

D09's additional hedge update is revision2, economic/available19, received23,
target4 (old target0), same node/factor/numeraire/lattice, event/source950000.
At the client frontier before23 the original mandate must remain; mutation
of the unreceived target cannot change earlier actor decisions. The old
negative commitment remains through effective cancellation/receipt. Supply an
explicit symbol1 positive opportunity at30/price10/50000lots, max-age0; never
turn a negative opportunity into a positive fill. Exact realized fill totals
and residual integral are **not inferred** from W14's later-received target1
case. The independent signed-count oracle, clock endpoints and state partitions
must be sealed by cold gates before D09 input is execution-ready. If recovery
does finish with target4, spot3 requires final position+1. With the intended
late fill0.5 and terminal cancel receipt26, known hedge=-2.5 at26, so the
intended buy is35000lots, not40000; original negative capacity at28 cannot
fill a positive order. The conditional terminal residual is
`0.0001 * replacement_buy_lots - 3.5`. Its intended integral through40 is
49e-9 BASE-seconds, computed from the independently registered intervals,
not from the output summary. Report actual/in-flight
and incomplete states instead if constraints prevent it. Do not alter the target
or add liquidity after looking at outcomes. Full reversal/cost-basis/protective
teardown under LEG-11 remains outside this narrower obligation.

## 5. Failure Ingress: No Invented Status Injection

`OrderExecutionRecordedReport` accepts incremental/cumulative **quantity facts**
and explicit matching financial operations/corrections. It has no reject,
expiry or cancel-reject status field. A zero-fill recorded notice does not
represent stop rejection or expiry. Moreover `OrderExecutionBundle` explicitly
forbids recorded reports together with an algorithm bundle. Private
`AlgorithmStateV1.receive_report`
is source-level policy ingress, not the public financial endpoint.

For G01, D01N uses native-locus incremental/fill-OCO bracket, opening Q2000/A0,
unit quanta, entry buy10 limit100 at0, deadline100, maximum_actions6, TP4
trigger/limit110, stop95/limit94. Entry opportunity10 at100/time1; LAST110 at2
then LAST90 at4. Lower price band100 admits entry/TP but naturally rejects
stop94 with PRICE_BAND. There are no exit opportunities or recorded reports.
No manual account drain,
unsupported native hook, forged cashflow, margin relaxation or edited saved
report is admitted. Native local commands reject at4, not the literal's5, and
same-clock report wakes are drained. Current policy retries bounded stop6,
then cancels live TP on MAXIMUM_ACTIONS. Expected final gross Q1000/A10/NAV2000
does not make its transient trace the literal pre-decision terminal snapshot.
D01N is a proposed public semantic variant; accepting it instead of exact P04
requires an explicit disposition, not alteration of the original fixture.

G02's protective children are GTD at the **same parent deadline**. A stop-only
expiry5 with TP still working cannot be obtained by copying the entry GTD or
shortening that shared deadline. Definition invalidation cancels orders, not
this specific expiry. Given an authoritative early expiry, current policy
terminalizes that child and retries stop6 subject to action capacity; it does
not imply a new no-retry rule. G03's normal admitted cancel is accepted;
`ORDER_ALREADY_TERMINAL` cannot preserve executable TP2. A pending-action race
can reject a second cancel but adds another control/eventual cancellation and
is not exact P06. Current report handler preserves TP2, enters
Incomplete/KNOWN_CANCEL_REJECTED and requests correction of live children;
no arbitrary market exit is permitted. These are source semantics to test,
not fabricated public delivery fields.

Thus exact G01-G03 keep `HOLD_EXACT_TUPLE`; their literal
amounts remain pre-registered expected obligations, not fabricated endpoint
requests. Source-level expected-report controls can be proposed separately and
labeled honestly. Any new public fault/expiry/cancel-rejection mechanism is a
contract/implementation change requiring owner approval and native qualification.

## 6. Independent Oracle And Negative Gates

Use exact integer counts/Decimal/Fraction for fills, principal, fees, reserve
transitions, shared remaining liquidity and matched ratios. The oracle consumes
**actual** commands/orders/reports/postings; it does not implement an alternate
matching engine or compute expected results from the output summary itself.
For each case join policy/package/node/task/order/command/revision/report IDs,
all event clocks and report provenance; reject cross-case aliases, missing rows,
phantom fills, duplicate principal, early reserve release and silent truncation.

Reconcile available/reserved/locked separately, all liabilities and position
lots/cost basis. Sum native package balance views back to the one account, not
independent wallets. Valid valuations use original FX/mark vintages and masks;
no stablecoin peg or timestamp refresh. Monetary integer fields require equality;
existing independently justified floating risk/NAV tolerances stay unchanged.
Physical, client-known and projected residuals require their distinct frontiers.

Required cold negatives before execution: overlapping closed ID range; wrong
source revision; missing getter/mask; malformed dtype without casting; omitted
history; unknown string/count bound; incomplete publication; duplicate source
budget; hypothetical/early reserve release; future received report/mandate used
early; mismatched quantity quantum; false full package completion; residual
integral in wrong time unit; treating an unavailable risk value as zero.
Save financial output before assertions, preserve every FAIL and charged call.
Cold re-audit can reuse a saved packet; a new prefix terminal run requires its
own granted/debited account. Do not promise exact durable checkpoint recovery.

## 7. Output Admission: Full Surface, Not Source-Only Reuse

The current `actual_counts.derive` is explicitly buy-only static IOC and
`actual_domains.plan_for` sets package/risk metadata null. Those finite
certificates do **not** admit D04-D09. Do not rename those requests W0/W1,
zero out nonempty bundles, or omit returned child/package/history fields.

Use the already pinned six-class `actual_roster.json`: financial67getters+1method,
orders107, liquidity20, algorithms23, packages30, observations27. Getter counts
are schema coverage, not actual array counts or a packet-size certificate.
Extend only research capture/oracle adapters through the shared Layout/
CapturePlan/ClosedCapture and immutable blob publisher, not a second codec.
Both normal and exposed partial/error returns must be losslessly retained.

Before native admission, prove source-bound finite maxima for every class,
scalar/string/list, all array rows/masks, aliases (count each occurrence),
optional presence and metadata. Include algorithm task/child/trace/status and
description; package leg/mandate/match/risk/balance/trace; risk_summary and
native/history aliases; financial postings/reservations/operations; callback
and scheduler outputs; exception attributes and publication sidecars.
Trace bounds from source are at most `8*A+32` algorithm rows and `8*S+32`
package rows (A32/S256). These **alone** do not bound scheduler fanout, all
financial events, risk scenarios or formatted description lengths. If a trace
drops rows needed by an assertion, retain the result as uncertified; do not
claim lossless audit or increase a runtime trace cap silently.

Proposed immutable input guard domain: one account, <=3currencies, <=3order
symbols, <=1position, one algorithm/A32, one package/<=2trade nodes/S256,
attempts<=8, <=8opportunities, <=1hedge revision, <=1scheduled cancel, no
arbitrary callback, random policy, external flow, debt, product lifecycle,
carry or unbounded source stream. Request horizon0..100ns. Observations opt-in
opening0, declared finite grid and event captures, <=1024snapshots under V1;
must additionally source-bound actual event/cell expansion before execution.

Keep existing writer ceilings: <=256array occurrences, <=4MiB array/expanded
NPY/archive+header/encoded domains, <=256KiB header, nesting<=24. Recompute
conservative ZIP/NPY/JSON/exception overheads; do not assume compression ratio.
The combined per-request declaration is currently **HOLD_OUTPUT_BOUND**, not
`DECLARED_WIRE_DOMAIN_FITS`. A numerical requested cap is not a proven bound.
Require input/source/wheel/capture-plan hashes, complete source proofs,
strict masks and an explicit passing preflight before any staging/account.

## 8. Execution Ladder And Resource Proposal

This approved step: source/metadata design and strict registry/link/hash checks
only. One main reader/two bounded read-only reviewers, no scratch/deletion;
new tracked metadata<=256KiB, metadata commands<=30s each/<=60s total and
RSS<=512MiB. Preserve previous source upper527.168993/600s and financial
execution upper577.677243/2400s; add verification and closeout debit, no reset.
Disk>=5GiB, RAM available>=512MiB and free inodes>=10000; do not delete protected
source/evidence/data/wheel/environments to make room. Current sourceproof6MiB,
execution40MiB and phase96MiB caps remain unchanged; do not place this design
in the sourceproof lane with only28672B historical headroom.

Recommended next grant: implement the six mixed typed request builders plus
the separately labeled D01N variant, independent
cold oracles and full output/certificate extensions plus pure/architecture
gates; resolve the three failure ingress contracts in parallel, no new core
capability. Proposed preparation/pure<=300s total/120s per command, one worker,
RSS<=512MiB, scratch<=32MiB, retained<=2MiB in a separately declared lane,
within the existing whole-phase cap. This is a proposal, not executed here.
Budget amendment is needed if the source600s ledger cannot contain it; do
not silently reset the source clock or spend the native budget as pure time.

Only after executable inputs/oracles/output domains pass, present the exact
minimal native case/prefix count, task/fill/row maxima, exact artifact and fresh
staging budget for separate approval. No automatic9/18run grant. No new Rust
build is proposed unless a separately approved actual defect requires it.
Stop on a new failure, preserve the complete packet/call debit; no automatic
retry, replay of successful accounts or clock/economic retuning.

## 9. Exit And Limits

Preparation exits when all9gaps have a definite ingress disposition, mixed-case
blueprints/units/clocks/economic targets and missing oracle/output proofs are
explicit, named witness reuse is bound, metadata/custody checks pass and a
no-scratch receipt exists. This exit is **design completion**, not conformance.
Source-only11fills, strict ADP-L2 0/6, queue/impact/actual-latency identifiability,
base-fee/nested guard and accepted16.4limits remain unchanged. Native execution
still needs approval; no phase16.6/CI/push/release.
