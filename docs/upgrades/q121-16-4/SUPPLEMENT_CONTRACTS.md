# Q121-16.4 U01-U10 Contracts And Expected Traces

Date: 10 November 2026 UTC. **CONTRACT_LOCK_PREPARED_NOT_RUNTIME_QUALIFIED**.
This is an additive preparation record, not new executed domain evidence.
Read the [admission](SUPPLEMENT_CONTRACT_LOCK_ADMISSION.md),
[machine contract](supplement_contracts.json) and
[witness inventory](witness_reconciliation.json). Original cards and historical
receipts retain their own status; no mandatory clause is waived here.

## Authority And Evidence Rules

The owner approved preparation of U01-U10, not native/financial execution or
D01/D02 acceptance. Standard-library metadata/hash/arithmetic validation is the
only executed work in this round. No runtime, tests, tool or example is changed.
No source fixture is imported to manufacture an expected trace.

Authoritative links: [04 account](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[05 carry](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[06 products](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06),
[07 risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07),
[12 families](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12),
[13 APF](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-13),
[03 FFI](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03)
and the [data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
Consumer decisions/estimation/rendering remain owned by 16.6; final installed
artifacts by 16.8. Preparing their producer inputs does not start those phases.

Each eventual case must seal request, source revision, policy, profile, units,
all clocks, artifact, expected trace and tolerance **before** its actual output
is read. Match by semantic event ID plus revision/sequence/microstep, not by
row position or terminal equity. Preserve economic/available/received clocks,
cause links, exact currency counts, lots, cash, claims, debt, reservations,
fees and pending obligations. Exact integer assertions stay exact; floating
assertions use the already declared component tolerance, never a new global
epsilon. Missing expected schema or tolerance blocks that comparison.

Cold expected values come from an independently specified literal ledger or
Decimal/Fraction equations and raw admitted inputs, not copied native output.
Metamorphic comparisons supplement, not replace, independent arithmetic.
Every mutation needs an unchanged prefix and a later positive/rejection control
showing the mutation was actually exercised. A mutation that is never consumed
cannot receive causal PASS. Synthetic facts stay synthetic; counterfactual
rates on real prices stay modeled sensitivity, not observed market truth.

## U01 - Public Receipt Causality

**State:** fixture contract prepared; native execution awaits approval.
**Source:** `tests/families_q12112/receipt_options.py` and
`test_receipt_options.py`; all three admitted forms: distribution, rebase, share.
Use their public family coordinator/actor, not an account-only supplied-fill
substitute. This bounded contract stops at time 21, before the hedge fill at 22;
it does not certify real issuer sources or the full redemption campaign.

Freeze the existing fixture's currency quanta, fee 0.001, 8 BASE debt, 10 BASE
equivalent receipts and short 2 BASE hedge at price 50. At time 18, all forms
have total quote cash 899.9, net delta 0 and NAV 999.9. Growth becomes available
at time 20. Base growth is 1 BASE; value mutation makes it 2 BASE. At time 21:

| Form | Base quantity/claim | Mutated quantity/claim | Base NAV / delta | Mutated NAV / delta |
|---|---|---|---|---|
| distribution | 1 BASE receivable | 2 BASE receivable | 1049.9 / 1 BASE | 1099.9 / 2 BASE |
| rebase | 11 receipt units | 12 receipt units | 1049.9 / 1 BASE | 1099.9 / 2 BASE |
| share | 10 shares, ratio 1.1 | 10 shares, ratio 1.2 | 1049.9 / 1 BASE | 1099.9 / 2 BASE |

Derive these from quote cash + receipt/claim value - debt value + hedge MTM,
not a saved terminal NAV. Share mutations must also change causally dependent
hedge-factor/risk facts at or after time 20, never an earlier risk snapshot.
The actual hedge remains -2 BASE at 21. A newly requested hedge is not a fill;
its free/reserved split is checked by U07 rather than guessed from NAV.

Availability control moves growth **and its dependent facts** to time 25,
outside the time-21 horizon. Earlier actor/context/command/ledger prefixes must
match; at 21 NAV remains 999.9 and delta 0. No stale factor may expose growth.
For distribution, keep a separate post-21 payout-availability control: moving
the time-24 first payment to 25 leaves the time-24 claim unspent; at 25 the
same 40 BASE counts move from receivable to cash once, with no income twice.
Rebase/share have no cash distribution in this profile: payout is inapplicable,
not a zero-valued synthetic payment. A separate late-yield negative control
must retain the existing unsupported-late-entitlement rejection; it must not
use the later inventory or silently backfill a successful accrual.

## U02 - Real-Price Funding Mutation

**State:** short recipe prepared; fresh financial runs await separate approval.
Reuse `tools/q121_runtime/pilot164_request.py` and `pilot164_policy.py` and the
retained ETH week, not a download, optimizer or repeated two-year campaign.
Historical pilot decision is Jan 3 2022 00:00 +1 ns, entry 01:00; retain that
identity. It must not be relabeled as the later +1 ms campaign convention.

Select the first funding boundary strictly after entry by source order, not
outcome. Before launch, bind its raw record/event ID, exact `calc_time`, prior
closed reference candle, source revision, actual eligible lots and rounding
law. Prefix cutoff is strictly before its availability. Baseline and mutation
share prices, earlier predictor records, policy and inventory facts. Change
only that later final payment rate, plus a separate explicit correction with
a new event ID/revision at a later frontier. Never rewrite sealed entitlement.

If eligible physical quantity is q, reference p and rate r, payment is the
existing currency-quantized value of -q*p*r. Expected mutation cash difference
is **round(payment_new) - round(payment_old)**, not necessarily rounded
rate-difference. A tiny arithmetic control with q=-3, p=100, r=0.001 gives
+0.3; r=0.002 gives +0.6 and a +0.3 difference. This control is not a new
real-price result. Match complete pre-cutoff actor/account prefixes, actual
payment, correction, liabilities and final bridge. If exact boundary/lots or
correction provenance cannot be sealed, do not launch that case.

## U03 - Rename And Economic Denomination

**State:** transformation contract prepared; per-builder input sealing and
native metamorphism require separate approval. The bounded matrix is one
accepted base profile for each of funding, basis, financed-carry, basket,
triangle, pair, cross-venue, pre-expiry calendar and shared account. Adverse
variants and other profiles do not inherit this matrix result.
This is a proposed first tranche, not a reduction of U03's original all-accepted-
profile obligation. Remaining accepted profiles must be indexed and admitted
or explicitly dispositioned by the owner before whole-tuple closure.

Three arms per row: unchanged baseline, bijective entity rename, and reporting
currency denomination x100. Rename all referencing IDs, causes, bindings,
wallets and policy state using a sealed bijection, preserving semantic order
and tie-break identities. Compare inverse-mapped complete traces, not aliases.

Denomination is not increasing capital, physical inventory, leverage, time or
lot size. Freeze an explicit field-unit registry before lowering: reporting
currency quantum x100, its counts unchanged; other currency quanta unchanged;
FX of other currencies into reporting units x100, reporting currency FX=1.
For a quote/base price, apply s_quote/s_base to price and its quantum, where
s_currency=100 only for the redenominated currency. If that currency is itself
an instrument's base (for example a triangle leg), its base-quantity quantum
also scales x100; raw lot counts and economic physical inventory stay unchanged.
Do not assume every price scales x100 merely because NAV reports in that unit.
Absolute reporting-currency amounts scale; dimensionless rates/haircuts do not.
Fees expressed as counts keep counts; foreign-currency fees keep their own
quantum with transformed FX. Declare dimensions of derivative marks,
multipliers, risk factors and tolerances explicitly in the registry before
transforming them; do not infer their unit from a field name alone.
Unknown dimensional fields, mixed unit assumptions or unsupported product
profiles fail input admission; never multiply every float indiscriminately.

Inverse-normalized cash/postings, fee attribution, NAV, IM/MM, reservations,
actual commands/fills, residuals and pending debt/claims must match eventwise;
returns remain identical. Quantization grids must be economically equivalent.
Keep rounding residuals visible; no clipping, parameter retuning or widened
tolerance to force a match. Existing old-wheel base packets are not current-
wheel baselines without an exact dependency join.

## U04 - Short-Option Admission, Not Opening Holdings

**State:** existing modeled-law fixture prepared; native grant pending. Use
the existing European direct-cash `premium_call`, before expiry, not the
blocked observed expiry-future profile. Money quantum 0.01, one-lot quantity
quantum/multiplier 1, FX/collateral factor 1, no fees/floors/add-ons. Opening
position is flat. Base option mark 10, scenario mark 30, scenario IM/MM scales
1 and 1/2. SELL one lot at limit 10 at time 1; an executable opportunity arrives
at 2. Post-fill cash C+10 offsets liability 10, so NAV/collateral C; scenario
loss 20, IM 20, MM 10. This is an independently specified scenario, not a new
venue margin model.

| Opening cash | Expected admission | Actual trace required after execution |
|---|---|---|
| 19 | reject, incremental IM deficit 1 | cash 1900 counts, flat, zero fills/reserve |
| 20 | admit and fill | cash 3000 counts, short 1, liability 10, NAV 20, no remainder reserve |

Freeze prospective state and rejected pre-mutation fingerprint. No premium
cash before an accepted fill, no ghost fill or leaked reserve. Bind the actual
order-risk profile and scenario dependencies; snapshot-only short inventory
does not close T58. Sources: `account/native_currency/operations.rs`,
`account/carry/orders/risk/policy.rs` and `account/risk/tests.rs` under
`rust/crates/quantbt-engine/src/`.

## U05 - Actual Partial Recovery And Remaining Deficit

**State:** explicit modeled recovery fixture prepared; native grant pending.
Adapt `tests/packages_q12111/test_risk_recovery.py`. Money quantum 0.01, FX 1,
opening linear short 2 at entry/mark 10, cash 7 and principal debt 2, no accrual
or repayment event. Initial IM/MM rates 0.1/0.05; shock changes them to 0.5/0.4,
available at 5, received at 8. Client must not act on that shock before receipt.
Declare reduce-only BUY 2, but provide only one actual lot at 10 at time 10;
equal maker/taker native-per-lot fee 0.25. Stop before package deadline.

| Boundary | Independent expected state in currency units unless labeled counts |
|---|---|
| opening | NAV/collateral 5, IM/MM 2/1 |
| shock | IM/MM 10/8; deficits 5/3 |
| accepted recovery order | available/reserved 650/50 counts, no paid fee yet |
| one lot filled | short 1; paid fee 0.25; available/reserved/principal 650/25/200 counts; NAV 4.75; IM/MM 5/4; deficits 0.25/0 |
| committed mark 15 and matching risk update | UPL -5, NAV/collateral -0.25; IM/MM 7.5/6; deficits 7.75/6.25; `BankruptOrUnresolvedDeficit` |

The other lot, its fee reservation and principal remain. No second fee, forced
close, repayment or debt erasure. Recovery action is declared by policy, not
claimed to reproduce an exchange liquidation waterfall. Compare actual fills,
costs and remaining account at every boundary, not only a planner's proposal.
Require negative controls for future/unreceived shock and a missing/stale mark;
unavailable valuation is not zero. Status precedence stays the current
`account/risk/assessment.rs` law; no new deficit-resolution capability.

## U06 - Free Quota, Absolute Grace And Rate Availability

**State:** existing-law expectations prepared; nonlinear tiers remain blocked.
Use the existing [carry contract](../q121-05/carry_contracts.md),
`src/quantbt/core/carry.py` and
`rust/crates/quantbt-engine/src/account/carry/math.rs`.
For per-period terms, accrual is the currency-booked amount
`max(P-F,0) * r * max(end-max(start,grace_until),0) / period`.
Only positive eligible accrual may receive the declared minimum.

Money quantum 0.01: principal 10000 counts, free allowance 2000, capacity
10000, rate 0.01 per day D, absolute grace_until=2D, minimum 1 count, terms
available at 0 and fresh beyond 3D. Accrual events at D/2D/3D expect interest
increments **0/0/80 counts**; the last is (100-20)*0.01=0.8. A further one-count
borrow during grace is capacity-rejected: grace is not extra credit.
Post-grace principal **amounts** 19/20/21, free amount 20, expect 0/0/1 interest
count. Explicit zero rate yields zero even with minimum 1; stale zero terms
still fail freshness. Missing borrow terms fail rather than imply free credit.

`CarryEvent.rate` defaults to the explicit typed value `"0"`; omission of that
API field is not evidence of missing provider data. A missing source rate must
be blocked by source admission unless a modeled assumption is separately
declared. No silent unknown-to-zero normalization. The admitted law already
has flat-rate free quota and absolute grace; it does **not** supply nonlinear
rate tiers, rolling quotas or relative per-loan grace. Collateral tiers cannot
substitute. Those capability rows remain BLOCKED, not new laws to implement.

## U07 - Independent Admission, Reservations And Profile Changes

**State:** dynamic table prepared; full request sealing/native grant pending.
Linear mark/fill 100, cash 25, flat opening, money quantum 0.01, quantity and
multiplier 1, FX/collateral factor 1, IM/MM 0.1/0.05, native-per-lot fee 1.
For same-price completions, NAV=25-paid fees; IM=10*abs(lots), MM=5*abs(lots).
Reservations remain collateral, not an extra fee expense.

| Step | Expected independent decision and committed state |
|---|---|
| W BUY 2 | completion NAV/IM/MM=23/20/10: admit; flat, available/reserved 23/2 |
| X BUY 1 while W works | joint completion 22/30/15, IM deficit 8: reject X; W/reserve unchanged |
| amend W TOTAL 3 | same joint deficit: reject; preserve original revision/total/reserve |
| separate fork amend TOTAL 1 | completion 24/10/5: resize; flat, available/reserved 24/1 |
| main branch fills one W lot | NAV/IM/MM=24/10/5; long 1; available/reserved 23/1; paid fee 1 |
| activate fee 2 and IM 0.12 | actual NAV/IM/MM=24/12/5; no fee paid just for activation; same cash/reserve |
| attempt remaining fill | prospective 22/24/10, IM deficit 2: cancel remainder before fill; long 1, available/reserved 24/0, cumulative paid fee 1 |
| fee-only fork, unchanged IM | prospective 22/20/10: fill; long 2, cash 22, cumulative fees 3 |

Seal economic/available/received order of each update before execution. Use a
nonempty one-trade PackagePlan for PackageRiskUpdate; do not fabricate an empty
package merely to activate a profile. Compare working-order completion subsets,
fee reserves, rejected mutation fingerprints and returned rejection reasons.
Future/stale/missing or `venue_exact` unsupported profiles give unavailable
risk, not zero IM. An exposure-reducing label is not automatically risk-reducing
under a joint profile. Sources: `account/carry/orders/risk.rs`, `resources.rs`,
`fills.rs` and `packages/lifecycle.rs` under the existing Rust engine.

## U08 - Saved Archive To Canonical Returns, Without New Finance

**State:** cold input pair identified; negative/mapping checks preparable;
positive return-chain admission **blocked by checkpoint projection**.
Use the two exact packet manifests listed in the machine contract: calendar
adverse family (55 snapshots, 11 distinct sampled times) and current shared
adverse generic (406 snapshots, 181 distinct sampled times). The encoded
five-blob payloads plus extra report payloads total 57,235 bytes. Their native
artifact identities differ and must remain separate. No account is rerun.

Preserve sampled/economic/available/received clocks, sequence/microstep,
revisions, masks/issues, wallet/position offsets, price provenance and full
report fields. Wallet buckets include available/reserved/locked/principal/
interest/receivable/payable. Consume full saved NAV, not cash-only NAV or a
second subtraction of liabilities. Archive roles are research/retrospective;
market clocks do not become artifact-publication availability.

**Concrete incompatibility:** canonical APF mark timestamps must increase
strictly; these event histories legitimately repeat sampled timestamps. Do not
add fictitious nanoseconds, silently drop invalid rows or declare the existing
APF contract wrong. Without a reviewed event-to-checkpoint projection, positive
normalization must reject. Preparation does not approve such a new sampling
convention. A later explicit projection must retain the complete event tape,
invalid masks and scope of discarded intermediate checkpoints.

Zero capital-flow counts/buffers can support an explicit source-bound
ATTESTED_NONE attestation after request/report reconciliation; absence alone
does not. Borrow principal/funding/fees/interest are not investor deposits.
Unknown flows, missing/stale FX, revision-dependency mismatch, suppressed invalid
masks, terminal-only history and incomplete statuses must block exact returns
or remain explicit null/status, not fill zero. A stale calendar snapshot at
index 27 and surviving lots [599,-199] must remain visible.

Saved terminal values (calendar NAV 20096.7316811; shared NAV 19565.40392921,
principal 50000000000 counts, interest 48230594 and locked quote 1500000000000)
are **historical oracle observations**, not freshly computed independent
expectations. The packets do not overlap in time and contain no genuine
corrected-vintage pair: no paired dependence/contribution claim, fit claim or
CAU-12 economic revision PASS can be inferred from a metadata corruption test.
Archive production rights remain 16.4; consumer/decision/visual qualification
remains 16.6. No estimator or default is changed to bypass the clock blocker.

## U09 - Ownership, Failure And Literal Interrupt

**State:** split contract prepared; native/restore/child-process execution awaits
approval. Read `tests/native_event/test_q12103_ffi.py`,
`tests/orders_q12108/test_public_recorded_reports.py` and
`rust/native_event/src/feedback_financial.rs` as distinct surfaces.

1. On the exact current artifact, hold returned immutable arrays across the
   reset/drop operations supported by that surface; compare content/ownership
   and reject attempts to regain write access or reuse expired contexts.
2. On financial feedback, hold an owned decision snapshot across later
   callbacks/drop. Reentry, staged-command failure and cancellation must not
   replay committed financial facts. Its owner has no legacy retry/reset;
   explicitly unsupported checkpoint/reset calls must reject, not be invented.
3. Literal SIGINT is a separate owned-child test, not cancellation-token PASS.
   Use a child ready barrier at a declared callback/committed boundary; signal
   only its recorded PID, never the host, notebook, process group or service.
   Bound join at 10 seconds and each child at 30 seconds, reap all children.
   Expected partial status preserves committed facts, discards only unsubmitted
   rows and never publishes successful completion. If that financial surface
   does not expose the required interrupt/partial contract, record the blocked
   clause; do not add a handler or borrow another runner's diagnostic fields.

Run both declared GIL policies only where supported. Retain the old aggregate
FAIL and its individually passing nodes; they do not certify the new wheel.
Before launch, seal exact child cases/API methods and expected rejection/status
fields from the supported surface. A budget alone cannot authorize restore.

## U10 - Independent First Divergence, Not Terminal Equality

**State:** limited retained-trace cold contract prepared; complete trace
comparison is dependency-blocked, with a separate tiny native capture as the
fallback only after approval. The selected historical triangle packet is
12,470 bytes, SHA-256 in the machine contract; its six source pins match.
Existing actual-vs-actual facade equality is not an independent expected trace.

From the immutable input builder, not actual report rows, specify the order/
time/lot projection: fills at times 5/15/25, physical lots represented by counts
1000000/1980000/980100, fee rate 1% each. Independent terminal arithmetic gives
100*0.99^3=97.0299. A corruption of the second fill to 1980001 must first report
time 15, field `fill_delta_lots`, expected 1980000, actual 1980001; earlier
prefix remains equal. Also test wrong event clock, missing/extra event and
reordered sequence. Never sort away a genuine causal divergence.

This packet omits actual fill prices, mask/codes and fee-report/currency join
columns. A limited comparator can certify only its declared projection, not
full price/fee/account risk traces or ECO-11. Complete comparison requires a
fuller already-retained source-bound packet, or separately approved tiny native
fixture with independently sealed full expected trace. No optional external
framework install or weakened terminal-only substitute is needed. Preserve
first mismatch event, field, values, units, cause, clock and the matched prefix;
fixed fees and original per-field tolerance apply.

## Admission And Execution Order

**P0 (this approval):** contracts, arithmetic fixtures, source/schema/packet
inventory and custody only; zero engine/numerical execution. Completed checks
are reported separately from future domain gates.

**C1 (proposed next):** implement/test cold consumers U08/U10 and pure expected-
value/transform tables for U01/U03-U07. Audit saved packets read-only; no account
replay. One worker/thread, RSS <=512 MiB, <=120s/command, <=600s total, scratch
<=32 MiB, incremental retained <=4 MiB, phase <=128 MiB, disk >=5 GiB+32 MiB,
RAM available >=512 MiB. Existing interpreter only; any missing dependency or
insufficient trace stops its tuple, not a new install or simulated replacement.
This proposal is not executed by the present preparation approval.

**N (separate future request):** present a numbered immutable request/case index
and per-batch call count before native launch. Suggested ordering: U04-U07 tiny
risk/carry fixtures, U01, U03, U02 only if its market-recipe claim remains
required; U09 child/ownership as a distinct restore/runtime admission. A common
base may be reused only under full identity, not similar terminal NAV. For
planning, one worker/thread, RSS <=2 GiB, <=120s/native case, <=1200s/batch,
scratch <=64 MiB, phase retained <=128 MiB, disk >=5 GiB+64 MiB and RAM available
>=512 MiB. These are proposed ceilings, not approval or a validated runtime
forecast. No build is included; an unavailable exact wheel requires its own
restore admission. Source edits or unexpected financial failures stop the
affected batch; preserve failure receipts and seek a successor grant.

Every launch must recheck source/artifact/input hashes, supported schemas,
capabilities, independent expected values, clocks, custody and actual resource
headroom. Output must retain attempted/failed/partial dispositions before
rendering. Do not omit required facts to meet storage caps. Compare eventwise,
then financial/account/policy/metamorphic results separately. Do not label an
input/metadata or independent arithmetic check as native/accounting PASS.

## Remaining Decisions

D01 long activity/broader shared composition and D02 actual through-expiry/
three quarterly cycles remain **PENDING_OWNER_SCOPE_DECISION**. Existing option
and receipt real-source/lifecycle blocks stay unchanged. U11 belongs to 16.8.
No new acceptance waiver, full-guide PASS, 16.5 activation, CI or release.
