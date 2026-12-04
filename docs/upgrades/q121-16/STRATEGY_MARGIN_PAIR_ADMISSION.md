# Isolated strategy margin and pooled cross-margin

26 November 2026 UTC; owner requires both models, compared on common market
and strategy inputs. Base47590f3. Current697-source installed checkpoint is
retained; this new source does not inherit an installed qualification claim.
Legacy V2/V3 remains reproducible; new verification uses explicit V4/V5.

## Financial contract and ownership

For isolated mode, allocate actual initial capital to separate physical account
owners, one per strategy. Cross mode has one physical account with pooled
collateral and the existing NETTING ownership rules. Reuse existing immutable
market preparation, chronological matcher/account commit, fee/funding and
reporting contracts. Do not implement a second matcher or cash ledger. A
comparison runs independent requested models; it is not reporting replay or
summed standalone equity presented as cross-margin. Qualify serially with one
worker; no parallel performance claim.

Implement immutable typed capital/mode inputs and retain each actual account
result with explicit origin, rejected orders, pending work and source scope.
Validate the whole request and capital partition before any account. Preserve
completed actual subaccounts/prefixes on failure. Count physical engine runs
separately from top-level public calls. No mutable account/RNG reuse between
strategies/models. Start with static explicit linear-perpetual candle orders;
do not imply explicit spot-loan principal, arbitrary FX, dynamic packages or
Nautilus general-margin support.

## Liquidation prerequisite

Existing `_NativeEventReactiveSession._liquidate` performs conservative
non-fill account termination and zeroes equity. This frozen contract cannot
certify general executed margin liquidation. Add an explicit versioned
closeout policy through the same account owner: actual forced execution,
quantity/price/fee/slippage and owner-lot audit; preserve residual capital;
separate insolvency writeoff and an explicit halt-after-liquidation policy.
Keep old default termination unchanged. Share the ordinary committed-fill path
through focused helpers rather than copy its accounting. Preserve residual
path padding and cancellation/lifecycle. Unsupported native/partial liquidation
must refuse before accounts, not discard the policy or silently fall back.

## Verification and resources

First source gate authors typed-validation, capability-refusal, frozen-default,
physical ownership and recorded-result reduction controls. Freeze exact node
IDs/rosters after authoring and before execution. Pure tests deny actual Python
account construction and optional native imports. Register every later public
comparison request, literal fill/money/risk/outcome oracle, physical account
count and failure capture before running finance. Required finite geometries:
fee-only flat roundtrip; isolated buying-power refusal/shared admission;
collateral rescue; loss contagion; isolated opposite holdings/pooled netting;
funding/cost attribution; maintenance first crossing with actual liquidation
fill/fee/residual; pending/partial/error lifecycle. Both paths/clocks and complete
retention where supported. Reuse prior actual originals for cold reporting;
do not rerun completed old accounts for receipts.

One worker/numeric thread. Source/cold RSS<=512MiB; admitted optional native
controls<=1GiB. Command<=600s, lane<=1800s plus<=600shost custody, future
public call<=120s. Retained192MiB/scratch64MiB/publication16MiB; peak272MiB
plus5GiBreserve. Opening bytes/inodes/genuine preimages in
`strategy-margin-pair-05/opening.json`. Only disposable root is this lane's
`scratch`. Preserve source, private data, all original FAILs/logs/artifacts,
current consumers/dependencies and protected Codex archive. Require two
inherited hash reads, host PID/FD/maps cleanup and local coherent commit.
No build/native producer/CI/release/push/default promotion in this source gate.
General imported/corrected-product/funding/package/durable restore and wider
native execution remain OPEN until their separate actual qualification.

Initial pure gate:225PASS/3FAIL with all account constructors/native imports
denied. Mechanical extraction left two bare `self` arguments in capacity/state
delegation; no financial account executed. Preserve the original FAIL/source
generation, correct those bindings to the same owner, and rerun the frozen
228-node roster before any public finance. No arithmetic/oracle change.

The15 newly authored orchestration controls extend the pure roster to243.
First execution242PASS/1FAIL was a test assumption about scalar funding
observations: existing preparation retains a constant rate at every observation
and a separate event mask authorizes settlement. Correct that raw-rate
expectation; do not change the existing preparation/payment semantics. Preserve
the original FAIL and both test generations. No financial owner has run yet.

243-node successor pure gate PASS with all account constructors denied. Admit
the sealed `public-roster.json` and `public-fill-roster.json`:11 new top-level
comparisons/at most33 actual Python account owners, one worker,120s/call.
They cover flat fees, buying power, gap rescue, continuous first maintenance
crossing, two-symbol contagion, opposite inventory/netting, configured funding,
and four V4/V5 x OHLC/OLHC TP/stop/OCO cases including a pending limit.
Every request and literal signed-fill/price/fee/equity/funding/closed-count/
writeoff oracle is frozen before finance. Save complete original returns
before validation; on failure preserve actual owner prefixes and completed
accounts. No successful prior account is rerun. A new attempt requires a
registered source/contract successor; reporting corrections consume originals.

First actual sequence: flat/buying-power comparisons complete (six actual
owners); gap-rescue stops after its first actual isolated owner because the
independent audit still assumes non-fill liquidation. Preserve that prefix
and FAIL. Correct only the explicit new-policy audit/trace branch: derive
PnL from forced fills, derive a separate credit for negative post-fill equity,
preserve positive residual, and leave frozen default terminal allocation.
Admit authored audit/tamper controls and old terminal fixtures before finance.
Then allow exactly one same-request gap successor (three owners) under the
corrected source; do not rerun the two successful comparisons. Total ceiling
12 top-level calls/34 actual owners, including original stopped authority.

The gap successor passes. The continuous first-crossing comparison completes
all three actual accounts and reaches the predeclared positive residual
6.7818947368421, but outcome validation incorrectly requires a writeoff row
for every liquidated account. Keep its complete original return/FAIL. Add
strict new-policy validation against actual forced fills and independent
post-fill cash; require a credit only for actual negative equity. Author both
positive-residual and insolvency episode controls, then consume the already
saved first-crossing result cold. No additional financial retry is admitted
for this reporting-only defect. Preserve all earlier PASS/FAILs and costs.
