# Modeled product settlement repricing after a fill correction

27 November 2026 UTC. [Admission](MODELED_SETTLEMENT_REPRICE_ADMISSION.md),
[ADR](../../adr/ADR-Q121-018-modeled-settlement-fill-reprice.md),
[result](modeled_settlement_reprice_result.json). Explicit V3 source authority
now composes a fill correction with dependent modeled claims in the existing
native account. This closes the named modeled claim gap beyond P16/P17; it does
not close general outcome/append/native execution requirements. Whole completion
remains false. No CI/release/push/default promotion or arb/orderbook/FFI phase.

## Authority, accounting and existing endpoints

Use `ProductEvent(kind="authorize_fill_restatement_v3",
payload=(correction_operation_id,), ...)`. The authorization and correction
share the same availability boundary; the correction's `causation_id` names the
authorization event. Authorization must have completed first, carry no fees,
and use revision0. Missing/future/wrong/conflicting authority refuses. This is
input economic authority, not another user permission or a new endpoint.

The existing native correction exposes exact positions before original product
settlements. The same original payoff/rounding function prices the revised
model rights at each original official fixing. It does not replay prices,
strategy or matching. Native pre-fill positions feed the existing trade-basis
owner, preserving distinct trade/variation bases after additions or reversals.
Expiry stays closed; variation can retain a corrected residual position.

For old total A and signed remaining R, actual paid P=A−R remains immutable.
The revised total B gives remaining B−P. A20 claim with15 already paid becomes
payable5 when corrected model total is10. A busted fill gives total0 and refund
obligation15; no cash is silently refunded. `ModeledSettlementRevisionV3` posts
receivable/payable and compatible native realization only. It never adds a fill
or pulses Available. Original payout/payment/funding facts stay intact. Native
realization never mixes coin counts with quote counts. Fees are corrected once;
later funding uses corrected known lots, earlier observed funding stays fixed.

Existing supplied V2 TOTAL rights take precedence. Both orderings are checked:
supplied30 before model correction stays30, and model20→10 followed by supplied30
then another fill correction also stays30, even though the later model alone
would produce60. Legacy append-cash V1 lineage remains explicitly incompatible.

One native preview stages the original correction and every dependent claim;
account, claim metadata, trade basis and received effects publish together. Raw
financial corrections still cannot bypass order ownership. Recorded terminal
report corrections reconcile the actual order and account together. Working-order
corrections retain the existing explicit unsupported guard.

| Endpoint/profile | Backend/retention | Authority/default | Qualified artifact |
|---|---|---|---|
| `fill_replay(native_currency_v1)` + authorized model event | Rust/audit | same FinancialAccount/CarrySession, explicit opt-in |712core/fbfa887c, native10/c74f5b82|
| `event_driven(input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1")`, recorded terminal correction | same account/order owner | actual report lineage + V3 authority, opt-in |same pair|
| financial feedback QBTFC001 continuation at pending received decision | same native owner/audit | explicitly armed, immutable full request |same pair|

Capability `financial_product_model_restatement_v3` and its exact v3 descriptor
are required before execution. The existing ProductBundle/bridge is reused.
Financial/product enum variants append without renumbering existing durable
variants; new preview projection fields are transient, not checkpoint fields.
Derived claim IDs use the unused carry slot15 and committed-history ordinals,
remain below i64::MAX, and do not depend on the future suffix. Existing ingress
bounds exclude external raw/recorded operations from this reserved space.
Product trace action9 denotes authorization; complete claim revisions are in
the native operation journal, including `retained_supplied_total` provenance.

## Financial and reporting controls

970engine+166execution+47product+6recorded-order+12session safety tests PASS.
2189pure/source and per current wheel/sdist target PASS, including31new strict
capability/reader checks. Existing707Python members and475old Rust inputs are
hash-exact; the moved payoff law, default preview validation loop and old strict
reader body have exact joins. Architecture PASS. New controls cover quantity,
price, bust, sign reversal, paid/partial/unpaid claims, multiple variations,
fee/funding lineage, residual/reopened inventory, after-variation fills,
linear/inverse/premium/coin units, stale/foreign previews, tail faults/capacity/
overflow and atomic refusal. Existing legacy default guards still pass.

Main source/wheel/sdist controls have expected closed-action nets
4,34,−6,−6,23,20.65,61.5,24,4. These are complete predeclared physical-account
actions, never an asserted trade winrate from equity. Long quantity correction
finishes1004; long price correction1034; bust/short994; inverse actual conversion
1023; foreign premium actual conversion102065cents; multiple variations106150cents;
supplied-total precedence1024. The original V1-mix prefix remains incomplete at
1015 and is never labeled a closed outcome. Source additionally qualifies a
3→2@90 recorded correction at103150cents/net31.5 and the alternating supplied/
model authority sequence at1024/net24.

**Retained evidence failures:** one harness used fill_replay for an order bundle
and was blocked before native construction. Its successful event_driven source
successor returned the correct action net4 and original native header confirms
one fill, but that harness missed the order adapter's raw capture hook. The
complete report/metadata/header remain; its raw journal is NOT_CAPTURED and that
account was never repeated. A distinct3→2@90 source account supplies full raw
recorded-order proof, and both installed targets retain the original2→1@100 raw
case. Do not turn the missing original journal into a PASS or an unknown zero.
A compile missing-variable error, two invalid source-clock fixtures, two rejected
atomic edit attempts and the first cold dict/property adapter failure are also
retained; none authorizes replaying a completed public account.

Actual roster work:33public calls =29complete +3expected financial refusals
+1preflight-only refusal. Three durable logical controls add six process/session
instances, for38root session attempts. New known physical fills41 =37complete
full-raw fills +3refused-prefix fills +1complete report/header-only fill. Source
unit fixture instantiations and transient correction previews are outside this
rostered root-session census. Every inherited unknown debit remains, including
P16's additional0..1 missing first-callback prefix and earlier restore failures;
this is not a program-wide exact fill census. No new fill prefix is unknown.

## Received knowledge, restore and cold readback

Distinct durable controls enter3@100/fee2, pay observed funding6, expire at125
with claim75, and receive50. Authorized correction to2@90/fee1 gives model70.
At cut111 the physical account is1043/receivable20, while strategy knowledge
remains1042/receivable25 until report115. Receipt20 is known125 as cash1063.
A later1@80 correction gives claim45, payable25, known135. Actual refund25 is
known145; final1038 reconciles45−6−1=38. Restored pending views are bit-identical;
inherited fill1, physical suffix fills0. No prefix matching/account execution is
replayed. Arbitrary append restore is still required separately.

Both installed cold readers prohibit execution imports and validate34full raw
books (31complete,3partial), one separately labeled complete report/header-only
book, cash/position chains, canonical fees, immutable payments/funding/fixings,
claim sign deltas, source order report clocks/fees, action reports, actual-versus-
received state and continuation work. 1064raw original paths include962inherited
paths; every old FAIL/unknown and new failed capture remains preserved.

Current core wheel `fbfa887c000fd8440c55799160e2266779b385515147d61925be6e0f8db9b846`;
sdist `589013c47199a9c784658f3b47ba002d8a5f0a01187b0302be303b697f2c209f`;
native10 `c74f5b82558b85bab4bf206019ab9090eeb1ca33ab792002f0f240aed935154a` / ELF `9c8d221ab0019b39be2da534dadd3175ed6ba945cf0732965b7995edb7b8efc1`.
One offline local native build, one core wheel/sdist producer and one sdist wheel
rebuild. Only ignored inactive18scratch and exact superseded17repaired sites may
retire after host PID/FD/maps review and two inherited SHA reads. Keep current18
sites,06financial dependency, all source/data/private alpha/FAILs/raw/artifacts/
offline dependencies and the protected Codex recovery archive. The terminal
receipt records actual free-space change and the local commit.

General imported trade/strategy/package/cost/FX-capital authority, arbitrary
append restore and native general margin/partial/async/FX/hedge remain work.
Keep Python V4/V5static linear-perpetual certification, Nautilus opt-in owned
stop, declared OHLC/OLHC simulation paths, frozen V2/V3 reproduction and separate
ordinary close-target portfolio semantics. This qualification does not certify
venue matching or close the whole requested endpoint program.
