# ADR-Q121-007: Partitioned Risk And Currency Liquidity

Status: frozen implementation contract for approved Q121-07; tests pending.

## Authority And Boundary

Risk reads the existing FinancialAccountV1 and CarrySessionV1. It owns neither
cash nor fills. Snapshot preview forks that financial authority and applies the
same exact operations, including actual fee currencies. Recorded facts are never
deleted by an adverse risk assessment. Actual liquidation execution remains
Q121-08/11/12; a planned action is not a fill or spendable receipt.

Each physical account is one risk unit in schema v1. Attribution labels cannot
duplicate collateral or grant cross-account netting. Multiple netting sets inside
one account and simultaneous same-instrument hedge inventory are unsupported.
Risk currency is supplied independently from the reporting display currency.
The risk frame and each shock share its currency, frontier and instrument map.

## Frozen Arithmetic

Full-value economic NAV reuses Q121-04/06, including wallet, debt, interest,
receivables, payables and derivative value. Positive available/reserved assets
count once; eligible locked collateral is explicit. Negative assets and all
liabilities have weight one, never a positive-asset haircut. Receivables are not
eligible collateral before payment. Position economic value is included once in
equity collateral; initial/maintenance requirements are separate debits.

Collateral currency schedules explicitly choose marginal tiers or whole-balance
tiers, with finite increasing upper bounds and an unbounded last band. Factors
lie in [0,1]. Profiles have ID, revision, effective/known time and maximum age.
Missing, stale or future inputs give UNAVAILABLE, never zero or a gross fallback.

Gross baseline uses sum(abs(quantity * multiplier * mark * settlement_FX))
for linear/premium instruments and abs(quantity * face / mark * settlement_FX)
for inverse instruments. This is an explicitly declared gross exposure proxy,
not an option venue margin model. IM/MM are max(floor, rate * gross + addon)
plus explicit live-order IM/MM charges. Rates/floors/addons are profile inputs.

Scenario approximation jointly revalues each permitted account under supplied
mark/FX/collateral shocks. Loss is max(0, base economic NAV - scenario NAV,
base eligible collateral - scenario eligible collateral). IM/MM are
max(floor, maximum loss * configured scale + addon) plus live-order charges.
Scales, floors and order charges are nonnegative and IM cannot be below MM.
The collateral-loss term is deliberate and reported separately: no assumption
that a peg, haircut or borrowing credit survives stress. A dated venue-exact
profile requires independently supplied qualified rules/reference evidence;
schema v1 rejects that claim rather than inventing historical parameters.

Actual inventory, all-completed projection and adverse completion envelope stay
separate. At most eight commitment packets are enumerated (256 subsets), each
using exact existing financial application on an independent fork. Unfundable
model completions are explicit rejected paths, not fictional fills. Actual
residual/Greeks remain Q121-06 fixed-state outputs; pending orders never overwrite
them. No quantities of different factors are summed as one residual.

Live commitment packets are single-physical-account fill/spot/fee/borrow/repay/
interest/reservation proposals. Cross-account or lifecycle/correction operations
require their owning runtime, not a commitment label charging another account.

Each optional residual mandate declares physical account, the existing Q121-06
factor derivatives/unit, target and nonnegative tolerance. The same whole-value
chain rule is scoped to that physical account and evaluated independently for
actual and completion snapshots. Band membership is unavailable when delta is
unavailable. A typed piecewise-constant reducer integrates absolute actual
residual over economic time, retaining unknown intervals separately. It never
integrates projected inventory as actual or crosses factor/numeraire identity.
These fields implement the07 residual-band requirement, not a new Greek model.

## Liquidity And Planning

Available already excludes reserved/locked funds. For each currency and horizon:
liquidity = actual available + eligible settled inflow - due outflow; reservations
are disclosed but not subtracted twice. Future claims, unaccepted credit,
conversion proposals and foreign-account balances do not fund a due payment.
Borrow recall makes principal plus accrued interest due; payable amounts must
not be counted again as both a generic obligation and a source-tagged due item.

Status priority: UNAVAILABLE, BANKRUPT_OR_UNRESOLVED_DEFICIT (NAV < 0),
MARGIN_BREACH, SOLVENT_BUT_CURRENCY_SHORTFALL, BORROW_RECALL_PENDING,
SETTLEMENT_PENDING, SOLVENT_AND_LIQUID. All contributing flags remain visible.
Collateral-sensitive borrowing is previewed with the same risk assessment and
the bounded Q121-05 credit law; no unlimited auto-borrow or cash creation.

Planner returns restrict-new-risk/cancel-live commitments, then bounded supplied
repay/reduce/hedge/partial-liquidation candidates. Candidate priority is explicit;
within priority choose greatest reduction of maintenance deficit, then currency
shortfall in risk currency, then lowest actual fee cost, then stable action ID.
Reject a candidate increasing any account's maintenance deficit, introducing a
new currency shortfall, exceeding declared capacity or failing financial apply.
No action may rely solely on a reduce-only label. No improving feasible action
means STALLED; negative NAV remains unresolved, not reset to zero. Retry budget
is explicit and does not recursively execute policy. Terminal obligations remain.

Fees/releases are auxiliary: an executable action packet must contain its
principal repayment/borrow/position/spot operation. A fee-only rebate is not a
zero-capacity hedge. Reservation finalization validates the operation's physical
owner even when its price PnL and fees are zero; foreign resources cannot be
released by a metadata reference. Structurally invalid resource bindings are
rejected atomically, consistently with existing nonzero-spend ownership checks.

Borrow actions also cannot increase an initial-collateral deficit, even when
they repair a due-currency shortfall while maintenance remains covered. This is
new-credit admission, not a restriction on valid risk-reducing closes below IM.

## Cache, Numerical And Evidence Policy

Cache identity includes the complete exact financial state, snapshot frontier,
marks/FX, profile revision/content, due items, commitments and planner inputs.
Full recomputation is the oracle; no position-only or display-currency key.
Counts/IDs/times are exact. Analytics use abs 1e-8 + rel 1e-12 in risk currency;
reuse Q121-06 FD tolerances without widening. Synthetic scenarios are declared
model inputs, not observed historical liquidation paths. Public snapshots use
the existing single financial-request native call, with a versioned optional
risk bundle. No new account engine, strategy loop or phase-specific endpoint.

## Fixture Registration

Independent Decimal/Fraction goldens cover tier boundaries, debt at weight one,
equal/opposite common path and independent basis loss, short option shock,
closing an offset hedge, two physical partitions, missing due currency,
fee-currency scarcity, actual +2 / pending -1, preview/recompute, profile/FX/mark/
interest/reservation cache invalidation, future-vintage rejection and negative
equity. Retained Q121-06 inverse/option derivative witnesses are reused only where
source/contract identity remains valid. No optimizer or alpha economics run.
