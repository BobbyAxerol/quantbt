# Q121-12 Local Implementation Report

**Historical round1 report.** The W01 blocker below was subsequently approved
and closed in the [current continuation report](late_entitlement_report.md) and
[latest qualification](late_entitlement_qualification.json). Preserve the
original partial reasoning/results below; they are not the current phase status.

**Round1 disposition: PARTIAL; mandatory late funding entitlement was blocked
pending owner semantics. The whole phase has not passed its exit gate.**

Source branch `feat/v1.2.1-economics-apf`; baseline134c69e; family integration
commit20fceb6. No push, CI, version activation, installed-package qualification
or publication. No private alpha, new market download or optimizer run.

## Implementation

Existing `arbitrage`, `options` and `portfolio` facades accept an explicit
`native_currency_v1` typed family opt-in. Immutable stable identity bindings map
assets, custody accounts and instruments to request-local native IDs. One cold
validator checks scope and one existing order runner executes the request.
Callback commands are checked before submission. Matching, funds/reservations,
positions, debt/claims, product lifecycle and risk stay owned by
`CarrySessionV1/FinancialAccountV1`; Python does not replay execution or retain a
parallel financial account.

The opt-in takes `FamilyExecutionSpec` itself as the arbitrage spec, or
`financial_family=` on options/portfolio. It is not an implicit translation of
an old `ArbitrageSpec`. Mixed legacy account/fee/bar overrides reject instead
of being silently ignored. See [source examples](actual_route_examples/README.md).

The legacy linear route now rejects spot/inverse/option legs and nonzero or
invalid borrow/yield settings it cannot account for. A previously passing
comparison between two linear spot proxies is not treated as custody/debt
parity. Known linear-only legacy execution remains tested. Missing enabled
funding aliases retain the earlier explicit error; extra unknown aliases now
also reject instead of being silently dropped.

## Actual Economic Witnesses

These are public synthetic contract/policy fixtures, not historical venue data,
private alpha validation, profitability claims or empirical fill calibration.
Amounts below are native account value in the declared quote numeraire, not a
synthetic equity series. Each ordinary fixture starts with1000quote unless noted.

| Family / Witness | Actual Expected-Value Check |
|---|---|
| Basis | Buy spot2/short perp2 at100, exit105; four fee-bearing fills, final991.8 |
| Funding | Actual short2 entitlement, not requested10; payment+.2; final992.0 |
| Financed spot/perp | Borrow100, interest4 before repay104; final988.0; flat inventory does not erase debt |
| Dated calendar | Official fixing published after expiry; near claim10 paid4+6, far survives; explicit roll fills, final1007 |
| Stat pair | Strategy-owned prefix ratio-2 activates8; primary3, hedge-6; final997; depth-limited hedge-3 yields1000 |
| Basket | Shared150quote, priority/depth/reservations; actual4/2/0 assets, fees.8, NAV149.2; canceled leaves release funds only |
| Triangle | 100A ->198B ->588.06C ->97.0299A after output fees; three actual fills |
| Partial triangle |49.5A plus288.06C; NAV97.51 does not imply97.51 spendable A |
| Four-currency cycle | Four actual conversions; terminal96.0596A, native rounding retained |
| Prefunded venues | Separate account0 quote1000 and account1 asset2; gross4 minus fees4.04 gives1199.96, not1204 |
| Unfunded second venue | Primary asset purchase remains committed; opposite venue cannot sell that asset, one fill only |
| Transfer-dependent venues | Transfer2 assets credits1+1 at20/30; actual received full balance triggers order30, fill40; NAV1004 |
| Receipt distribution/rebase/share | Five actual fills, debt8 ->8.08 ->0, hedge-2 ->-3 ->-2.92, final asset2.92 and quote899.846; NAV1045.846 |
| European call/perp | Premium10, fees.2, official payoff25, hedge-.5 survives; claim/payment conserve value; final999.8 at spot130 |
| Joint risk | Actual hedge close changes required margin0 ->5; no venue-exact PM claim |
| Selected inverse | Recorded wallet plus reciprocal UPL stays100quote at80/100/125; variation settlement resets wallet/basis without new gain |

Literal per-bucket/lot/fill/claim/residual assertions live in
[family tests](../../../tests/families_q12112/).15 retained packets and45 matched
retention cost cells are indexed in [results](economic_family_fixture_results.json)
and [performance](performance.json). Whole-profile completion is not inferred
from these finite witnesses.

## Causality, Accounting And Limits

Future official fixing mutation leaves earlier cash/positions/fills unchanged.
Future ratio vintage changes cannot alter the already activated entry/hedge
policy. Future transfer credit mutation cannot create earlier spendable funds.
Received facts and physical inventory remain distinct; transfer credit itself
can trigger a callback. Partial liquidity, cancel leaves and ongoing debt/claims
remain visible. Score/compact/audit preserve the asserted financial state.

Source-linked actual fees are checked in input, output and third currencies;
display aliases and receipt symbol offsets do not change native economics.
Negative tests reject incorrect custody bindings and callback-generated commands
before submission. American/physical/quanto and unqualified chain/AMM/observed
profiles reject; negative conformance is not execution support.

Selected inverse valuation/variation settlement uses recorded opening state.
Inverse order matching is still explicitly unsupported by this modeled order
profile; no inverse order pilot is being claimed. No historical venue PM/RFQ,
bridge/finality or complex corporate-action qualification is inferred.

Package lifecycle completion is not an account-flat assertion. Native assets
and hedge positions may remain owned after all package work completes. Physical
NAV and native due amounts stay available; TWR/returns/DD remain
`UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL` pending Q121-13.

## Independent Reference

The triangle witness uses exact standard-library `Fraction` currency-flow
arithmetic (100 *2 *.99 *3 *.99 /6 *.99 =97.0299), alongside independent literal
ledger assertions for each family. The retained first-divergence index compares
actual native counts, not a second execution result relabeled as an oracle.
Same-request event/family comparisons prove adapter equivalence only; they do
not independently prove the common engine. No Nautilus parity certificate was
manufactured. Two known optional Nautilus baseline failures are excluded and
disclosed separately, not converted to passing tests.

## Evidence And Operational Status

The exact Q121-11 candidate005 wheel is reused only after matching all Rust
source pins. Wheel SHA256:
`82922d8f084e93b95b270f0fb6b6f8a258b5ffddef98bac6222d10e906626e7f`;
extension SHA256:
`fb7c1f7f20d1f2f304e41a8925682ea04cc31316b7ff2456dc1e6a3779749a0e`.
There is no native rebuild or site-packages mutation. These are private source
candidates, not a claim that public0.4.3 includes the Q121 contracts.

Earlier fixture failures are retained. Position fixtures initially omitted
initial risk, causing valid rejection; a receipt snapshot confused reserved
funds before fill with funds after fill. The first evidence manifest hashed the
Python loader under a native-hash label; V2 separately pins loader and actual
extension, retaining V1 unchanged. No fee, estimator or tolerance was relaxed.

All tests/imports ran under the stable serial OS-flock with one numeric thread.
The [local qualification](local_qualification.json) records exact final test
counts/source pins, architecture and candidate receipts. Cleanup is a separate
[operational receipt](cleanup_report.md), not financial or phase certification.

## Open Mandatory Contract

`W01-LATE-ENTITLEMENT`: core currently requires an entitlement's publication
time equal its economic boundary; later publication rejects. The existing test
proves this limitation and does **not** close the requirement. Owner was asked
to approve historical actual-lot resolution from committed canonical facts,
funding-before-fill at the same timestamp, sealed entitlements unchanged by
later trade corrections, explicit funding-correction only, and fail-closed
insufficient history. No unapproved mathematical/accounting policy is installed.

After that decision: implement the agreed core behavior, add late-publication,
same-clock/correction/retention/prefix oracles, rebuild only the changed native
source, rerun affected scoped gates and repeat exact scratch cleanup before
considering phase exit. Q121-13 is not started or requested for approval here.
