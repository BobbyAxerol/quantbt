# U04 Risk Price: Observed Admission Failure And Narrow Design

11 November 2026, Asia/Saigon. **DIAGNOSIS_AND_DESIGN_ONLY / FIX_NOT_IMPLEMENTED**.
Owner approves cold reconciliation, an independent arithmetic reproducer and
this narrow design. Four unspent pilots stay on hold. No Rust/source-core
patch, new build/native import/account/replay or phase16.5 is authorized.
See [the native admission](U04_U07_NATIVE_ADMISSION.md) and original
[sealed request/expectations](U04_U07_PREPARATION_REPORT.md).

## Actual Witness And Unchanged Requirement

Only `U04-cash-19` ran, once. The complete packet was persisted before the
oracle failed. It has 12 observations, cash1900counts, NAV19currency units,
zero fills/positions/fees/reserves. Terminal actual scenario IM/MM are0/0.
Reports are **Accepted at1 -> Canceled at2**. Cancellation reason is
`order risk initial deficit requires a nonreversing risk reduction`.
The registered requirement is **Rejected at1**, before commitment admission.
An accepted order canceled before fill is not equivalent. Thus financial
arithmetic may reconcile while the admission behavior remains FAIL_RETAINED.
Do not change the required report kind/time or tighten the input band to10.

The first cold failure was a separate schema assumption: the opening product
snapshot has only FX. Product-managed marks are materialized after definition
commit. The narrow cold fix permits precisely that flat pre-definition opening;
it still requires the actual mark/vintage thereafter. This does not waive the
behavioral failure. Original financial/parent/pure/probe FAILs remain unchanged.

## Source-Directed Explanation

In `orders/admission.rs:validate_working_order`, a SELL with a declared upper
band sets `reserve_price_ticks` to that upper band. The sealed request has
limit10 and band1..1000. `order_completion_proposal` then passes the same price
to `fill_operation` and the risk envelope. An upper execution price can be
conservative for fee reservation but optimistic for proceeds/NAV. At the actual
price10 opportunity, fill-risk preflight catches the deficit and cancels.

This path plus the observed trace supports the diagnosis; internal preview
snapshots are not exported, so no measured internal NAV1009 is claimed. The
values below are independent exact Fraction controls, not extra native runs:

| Control | Cash After Premium | NAV At Mark10 | Scenario NAV At30 | IM / MM | IM Deficit |
|---|---:|---:|---:|---:|---:|
| Cash19, execution10 |29|19|-1|20 /10|1|
| Cash19, optimistic execution1000 |1019|1009|989|20 /10|0|
| Cash20, execution10 |30|20|0|20 /10|0|

For fixed one-lot premium SELL, `NAV=cash+premium-mark`; scenario loss is
`NAV(mark10)-NAV(mark30)=20`. A SELL limit10 may execute at10; evaluating only
1000 cannot certify the entire feasible completion interval. No alpha,
estimator, fee/risk formula or tolerance change is needed to expose this gap.

## Proposed Contract For Separate Approval

1. Keep financial preview/commit and the existing admission predicate as the
   sole authority. Separate **reservation cost bounds**, **feasible execution
   price domain**, and **risk completion witnesses** internally. A fee reserve
   price must not automatically become the candidate revenue/risk price.
2. A fixed-lot SELL limit defines a lowest feasible execution price equal to
   `max(limit, declared lower band)` and an upper feasible price if supplied.
   For the bounded linear/premium, constant-quantity monotone case, certify
   the adverse end explicitly. BUY uses its own upper feasible limit/band.
   A market SELL without a finite required lower risk bound must fail closed
   unless the supported contract proves that no such bound is needed.
3. Fees, minimum charges, third-currency fees, quantity sizing and profile
   discontinuities must remain in the same preview. Do not universally assume
   that one endpoint dominates: quote-budget sizing changes lot counts with
   price, and fee tiers/nonlinear products may need multiple witnesses or an
   explicit unsupported-contract result. Do not claim a two-endpoint envelope
   is exact for arbitrary nonlinear products without a proof/test.
4. Apply the same declared price policy to admission/amend and accepted pending
   completions, including joint W+X envelopes. Preserve logical commitment
   slots, no-op dust rules, reservation ownership, old revisions and rejected
   mutation continuity. Actual fill checks remain at the actual price, never
   the bound. No extra cash, relaxed IM/MM or invented fills.
5. Keep public API/default recipes stable where the existing binding already
   declares sufficient bounds. Unsupported requests fail before mutation with
   an explicit reason; any new capability/handshake requirement is reviewed
   before building. Do not silently change the intended price-domain contract.

The reused SELL branch suggests broader inspection of linear shorts and spot
proceeds, but those routes do not gain a reproduced defect certificate from
this single option witness. Inverse/quote-budget/fee-tier implications remain
questions to cover, not claims already proved.

## Source And Native Gates Before Any New Pilot

Prospective tests: cash19 reject/cash20 admit; BUY/SELL price endpoints and
positive/negative inventory; fees reserved at their own correct bound; a short
close at adverse prices; TOTAL amend rejected without reserve/revision change;
joint pending completion; quote-budget/multi-currency/fee discontinuity explicit
support; no-op dust capacity; actual fill recheck; stale/future/unavailable risk;
Python transport/native lineage and retained observations. Use literal money,
lots, flags/clocks and existing abs1e-8/rel1e-12, not larger tolerances.

Rust implementation/source tests require owner approval. Offline Rust execution,
new exact wheel/RECORD/source/handshake qualification and fresh financial pilot
counts/resource admission are subsequent separate gates. The original account
cannot be called PASS or rerun under its spent slot; preserve it as a regression
witness. Unspent four and remaining29 are still unqualified. No release claim.
