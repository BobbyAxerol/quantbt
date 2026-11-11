# U04 Carry Price/Fee Source Successor

11 November 2026, Asia/Saigon. **SOURCE_IMPLEMENTED / EXECUTION_PENDING /
PREVIOUS_NATIVE_CANDIDATE_HELD / FOUR_PILOTS_HELD**. Still Q121-16.4.
[Approved contract/inventory](U04_CARRY_PRICE_FEE_WITNESS_DESIGN.md),
[plan](../../../upgrade/implement.md#q121-16-4),
[previous failed native qualification](U04_RISK_PRICE_NATIVE_REPORT.md).

## What Changed

The former single-price guard rejected the existing carry's linear SELL with
positive quote-notional fees. A low execution price is adverse for PnL but a
high execution price is adverse for fees, so reverting to the old optimistic
upper-price fill would be incorrect.

`risk/witness.rs` now owns a private typed, preview-only projection. For the
narrow supported linear branch it combines the lower SELL price with the
maximum signed native fee count per rule from canonical lower/upper arithmetic.
The builder preserves currency/rule identity and uses no float fee formula.
This is deliberately a conservative bound, not a reported/realizable fill.
`admission.rs` and pending completion in `risk.rs` share that builder. One order
still occupies one logical slot/bit; no doubled quantity or price-grid explosion.

New support requires fixed lots over the full tick lattice, static binding
rules, same-quote price-dependent fees, configured Gross risk and unit quote
collateral. Other unsupported cases remain explicit. The existing before-mask
deficit guard, eight-packet/no-op dust logic and BUY contract remain. The
[design](U04_CARRY_PRICE_FEE_WITNESS_DESIGN.md#safety-obligations) explains the
dominance argument and fixed-sequence/full-completion scope, including the
partial-partition/permutation limits found in independent source review.

## Expected Money Controls, Not New Measured Outcomes

| Registered Source Control | Literal Expectation |
|---|---|
| Linear SELL2, price100..200, 1% fee, cent quantum | Preview uses price100 and fee400counts; no notional cash credit |
| Same actual fills at100/105/200 | Canonical actual fees200/210/400counts; projection is not posted |
| Pending SELL2 plus candidate SELL2, mark100, IM10% | Cash48 passes joint IM40 after fee bound8;47.99 rejects |
| Public SELL1, limit10/band1..1000, mark10, IM100% | Cash19.99 rejects;20 admits; actual fill12 charges0.12, not bound10 |
| Existing complete spot/perp/funding fixture | **99,200counts** oracle unchanged; runtime restoration NOT_CERTIFIED |

These are literal test expectations. No optimizer, native account, saved-packet
financial replay or Rust test ran in this grant. Previous observed100,590 and
failed assertions stay historical; they are not replaced by expected99,200.

## Test Source And Verification

- Nine new Rust functions in `risk/fee_witness_tests.rs`: canonical mixed
  witness/no posting, actual fees, finite lattice dominance for open/increase/
  reduce/close/reverse, joint pending boundary, rounding/minimum/rebate identity,
  role selection, unsupported profiles, stale/future data, and the split-fee
  counterexample. The lattice registers505price/inventory combinations.
- One former unsupported-linear Rust test is updated to require the supported
  bound and native cash99, not optimistic notional proceeds. The other original
  adverse premium, lifecycle, dust and deficit tests stay.
- Two public source cases require exact rejection/accounting and one actual
  fee/report. The previous linear Scenario case remains unsupported with the
  precise Gross-contract reason, rather than being deleted or loosened.
- **All new/changed domain tests: NOT_RUN.** Static Rust syntax/format, Python
  AST, module ownership/import boundaries, docs links and diff checks are not
  compilation, native qualification or economic acceptance.

## Unchanged Authorities

`risk/policy.rs`, `orders/resources.rs`, `orders/fills.rs`, canonical financial
arithmetic/ledger and the existing carry fixture/oracle are unchanged. The
custody receipt pins those authorities. No public schema, endpoint, version,
clock, fee, sizing, funding, risk rate or tolerance changes. No new dependency,
Python financial fallback or independent accounting simulator.

Source review was read-only; the disjoint test author wrote source only. Both
agents are closed. Review supports the stated assumptions, not runtime PASS.

## Resources, Custody And Next Gate

[Metadata-only cleanup/custody](../../maintenance/Q121_16_4_U04_CARRY_PRICE_FEE_SOURCE_CLEANUP.md)
and [machine source receipt](u04_carry_price_fee_source_result.json) retain old
failures, wheels, packets and environments. No scratch/environment was created
or deleted, no service stopped, and no build/cache/consumer restored. New Rust
source makes prior artifact certification historical; the previous held wheel
also retains its independent missing end-of-build seal.

**Next approval requested, still16.4:** offline Rust execution, then a fresh
properly sealed native build/qualification only after source/resource admission.
Require the unchanged carry oracle across its retention/financing/funding
controls, new public controls and broad domain regression before promotion.
Pilot/account retries require their own later admission. Four held plus29
unadmitted cases remain33NOT_RUN; old58economic intents are unchanged. No
16.5, HTTP, CI/push/release or whole-phase PASS.
