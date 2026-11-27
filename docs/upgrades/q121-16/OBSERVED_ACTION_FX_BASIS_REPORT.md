# Observed FX basis for native account actions

27 November2026UTC. [Admission](OBSERVED_ACTION_FX_BASIS_ADMISSION.md),
[ADR](../../adr/ADR-Q121-023-observed-action-fx-basis.md),
[result](observed_action_fx_basis_result.json).

The existing native financial result accepts an explicit analytical reporting
lens: `result.with_action_fx_basis(original_request, policy=FinancialActionFxPolicyV1())`.
It retains the original before-execution action membership and immutable exact
request binding. It does not execute or mutate an account, matcher, cash, margin
or collateral. Default foreign-activity guards from22 remain unchanged.

Actual captured native dispatch ordinals and retained FX observations select
the then-known valid rate for each monetary root. Same-availability opposite
orders give different fee fixings where expected. A later quote cannot affect
an earlier root. Native original, signed and superseded nonzero activity must
still have fixing proof even where current counts are zero. Current corrections
use their original qualified fixing; separate actual funding adjustments have
their own roots. Unknown derived lineage or unavailable/stale/invalid rates do
not become a guessed scalar.

Static books with no carry/product/order owner have no captured dispatch clock.
Only that explicit case uses their before-bound constant FX input plus actual
native journal root clocks/rows. Metadata records this distinct authority with
null dispatch/event IDs. Dynamic owners cannot use this exception. Flat foreign
opening Available receives its own qualified opening basis; other imported
position, debt and resource requirements remain. Complete imported FX histories
need every prior original request/source. Foreign terminal balances remain
pending until actual conversion; open actions publish no synthetic FX loss.

Versioned conversion mirrors native_float -> observed f64 FX -> book_float:
per-root reporting quantum/rounding and native precision boundary. It is not
exact-rational arithmetic through the whole multiplication: native intermediate
rounding matters at ties. Current fee/funding vectors and original cost lineage
are compared against the shared native reconciliation. Net is authoritative
report-currency cash change less external capital at qualified fixings and
foreign opening value. Converted costs are descriptive, never subtracted twice.

| Original actual native control, repeated on each target | Independent result |
|---|---|
|Foreign100 enters at2, leaves at3; reporting cash stays1000|External reporting capital−100; closed-action gain100, no trading fill|
|FX3 observed before fee2, rebate−2 later|Both fees use3; allocated fee0, native net0|
|FX3 observed after fee2 at the same availability|Fee uses2 and rebate3; allocated fee−2, native net0|
|Foreign opening100 at2, actual sale100 at3|Reporting cash1300, baseline1200, action gain100; exactly one spot fill|

2383pure nodes/source and each installed target PASS (44new). Architecture PASS.
715old Python members/510Rust inputs are hash-exact. Shared cash/current-fee
numeric and payer laws are unchanged, with an explicit qualified foreign-opening
extension. Native977+166+47product+6recorded+12safety receipts are inherited on
exact unchanged inputs, not rerun. One725core wheel/sdist producer and one
sdist-wheel rebuild reuse native11 without native compilation.

Twelve actual public/native calls return12COMPLETE books/18physical-account
records/3spot fills. Every original native book precedes the report oracle.
Each source/installed cold reader denies native imports and financial execution,
checks all12FXbooks and transported reporting witnesses, six earlier foreign
books with unchanged default guards and explicit static lenses, six imported
funded/corrected histories and52old action views. All1149original paths remain
hash-preserved (1125inherited+24new); derived FX metadata is not another account.
The inherited missing raw complete book and unknown prefix remain explicit.
Zero completed financial accounts were replayed.

Retained pre-execution failures: the first old-book probe required a dispatch
sidecar that static books never had. The design now declares the honest static
journal exception above. Initial exact-rational design was corrected after
reading native conversion code before new financial execution. Genuine
preimages, original failures and every original result remain. No new failed
financial prefixes or unknown financial work.

Core wheel `3133d699dd2de7e046dd3972ef74356cf03deb1c8b93698e599da006ec51b2d0`;
sdist `a44c31f0dbc76e6d0c13b2b853a90b2a688c5aefd022a5aee902703e7af329ab`;
native11 `ce66983bf7a53893bc37cd91d0cb7b12cfb2693009e3810805c93dc74000612f` / ELF `e6a636040f66edc4deb1154fba00bc09af7d84b574898ed6885d288e8e0b72d8`.
Two full inherited protected SHA reads and host PID/FD/maps review gate exact
inactive23scratch and superseded22consumer retirement. Keep current23sites,
06dependency, all artifacts/source/private strategies/raw/FAILs/offline cache and
protected Codex archive. Terminal receipts report actual recovery and local
commit. No CI/release/push/default promotion or main arb/orderbook/FFI.

This qualifies the observed as-booked action FX basis above. Actual dynamic
controls cover raw capital/fee/spot roots, not every product or funding
composition. General outcome, arbitrary append/restore, shared strategy/package
ownership and native margin/partial/async/FX/hedge remain required. PythonV4/V5
static linear-perpetual, opt-in Nautilus owned stop, frozen legacy reproduction,
ordinary close-target portfolio and declared OHLC/OLHC scopes remain. Whole
requested completion is false; no claim of universal absence of fill errors.
