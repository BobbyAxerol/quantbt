# U04 Risk Price Source Implementation

10 November 2026, UTC. **SOURCE_IMPLEMENTED / RUST_EXECUTION_NOT_RUN /
NATIVE_QUALIFICATION_PENDING / FOUR_PILOTS_HELD**. This report follows
[owner-approved source admission](U04_RISK_PRICE_SOURCE_ADMISSION.md) and
[the contract](U04_RISK_PRICE_DIAGNOSIS_AND_DESIGN.md#proposed-contract-for-separate-approval).
Q121-16.4 remains open; no claim of full-phase or native behavioral PASS.
[Machine source receipt](u04_risk_price_source_result.json) records exact pins
and separates written tests from execution.

## Change And Economic Meaning

The new focused [completion-price policy](../../../rust/crates/quantbt-engine/src/account/carry/orders/risk/price.rs)
separates the existing reservation cost bound from the execution price passed
to canonical `fill_operation`. Place/amend and pending commitments use it;
actual fills keep their actual prices. Reservation code, actual matching/fills,
financial authority, margin predicate, tolerance, recipes and public schemas
are unchanged. Only declared price-contract failures become business
rejections; structural/arithmetic/provenance failures retain their stop path.

| U04 Control | Fee/Resource Bound | Completion Price | Required Result, Not Yet Executed |
|---|---:|---:|---|
| Cash19, SELL1, limit10, upper1000 |1000|10| Reject before commitment; IM20, deficit1 |
| Cash20, same terms |1000|10| Admit; IM20, deficit0 |

SELL limit uses the lower feasible price, rounded upward on the declared tick
grid; market SELL needs a declared finite lower bound. BUY retains its existing
upper/frozen-price completion, including quote-budget dust. This is not a new
universal continuous-price, partial-fill or nonlinear-risk envelope.

## Explicit Supported-Contract Boundaries

Repriced SELL must have fixed, **unrounded** capped leaves tradable at every
price tick. Testing only the rounded endpoint quantity is insufficient: three
leaves can size to two lots at odd ticks but three at an interior even tick.
The source now rejects that case rather than presenting it as constant size.

Price-independent base/per-lot fees stay in their native currencies. Common
spot/premium same-quote notional fees require the per-tick increase of rounded
fees to be bounded by the per-tick increase of proceeds; actual fees are still
calculated by canonical arithmetic at the completion price, not posted twice.

The following repricing cases fail explicitly before acceptance instead of
silently reusing optimistic upper-price proceeds:

- Variable quote-budget SELL; price-dependent third-currency fees; dynamic fee
  tiers; quantities whose exact lattice changes with price.
- Positive price-dependent fees on linear positions: notional/UPL improvement
  is not spendable cash to pay those fees. This is a deliberate restriction,
  including previously accepted requests, not a claim those routes are now
  fully supported under every band/fee combination.
- Discontinuous whole-balance collateral tiers; scenario quote-FX/haircut
  changes or non-unit collateral that invalidate the single-price proof.
- Repriced pending SELL with any pre-candidate mask having an IM/MM or native
  liquidity deficit. A better pending price can remove a prior deficit and
  change the existing predicate's reduction exception; cash dominance alone
  does not prove transition dominance. Healthy baselines and all normal W+X
  subset comparisons still use the existing predicate without relaxed gates.

These errors do not select another fee, margin model, price or recipe. Broader
multi-price support needs its own proof/contract; no unsupported case is called
PASS. No new capability flag or public field is advertised in this source round.

## Verification Status

**19 Rust source test functions are written and registered; all are NOT_RUN.**
They include direct preview controls and actual order-command lifecycle paths:

- Cash19/20 and joint pending cash39/40, literal premiums/IM and zero mutation.
- BUY/SELL bounds, market lower bound and tick rounding; actual-price recheck.
- Fee reserve arithmetic versus completion fees; native third-currency charges.
- Rejected TOTAL amendment keeps accepted revision, priority and a nonempty
  third-currency reserve; no invented fill or account mutation.
- Positive/negative inventory reductions; stale/future marks; preserved BUY
  quote-budget no-op and explicit unsupported profiles.
- Interior-price lot-count counterexample and pending-deficit counterexample;
  only declared contract errors become business rejections.

`rustfmt --check` on the three new modules and syntax parsing of the two changed
modules pass; `git diff --check` passes. Read-only peer review found the two
counterexamples above, which were addressed in source and regression fixtures.
These checks are **not compilation, executed Rust tests, accounting parity or
native behavioral certification**. No optimizer/alpha/financial replay was run.

## Custody And Cleanup

Metadata-only checks preserve 2,959 historical phase files, 1,146 old source
pins except the two explicitly approved existing Rust deltas, and eight sealed
financial packet files. New modules are additive. The wheel and failed receipt
are unchanged; old receipts remain historical, not current-source qualification.
No scratch, environments, builds, native imports, accounts or HTTP were created;
there is nothing to delete. See the [cleanup receipt](../../maintenance/Q121_16_4_U04_RISK_PRICE_SOURCE_CLEANUP.md).

## Next Gate, Still Within Q121-16.4

Request separate admission for offline Rust compilation/test execution over
the new modules and existing risk/pending/recorded/order suites, then exact
local native build/RECORD/source/handshake/consumer qualification with disk and
cleanup budget. Only after those pass may fresh U04 and remaining pilots be
separately admitted. The spent cash19 slot remains FAIL_RETAINED; four original
unspent pilots and 29 other cases stay held/unadmitted. No16.5/CI/push/release.
