# Pending-Dust Risk Envelope: Diagnosis And Proposed Repair

Date: 10 November 2026, Asia/Saigon. Phase: **Q121-16.4**.
Status: **INDEPENDENT_REPRODUCER_PASS / DESIGN_READY_FOR_OWNER_REVIEW**.
Production fix: **NOT_IMPLEMENTED**. Native build/parity/pilots: **NOT_RUN**.

This completes the [approved investigation](STAGE3_DUST_DESIGN_ADMISSION.md),
not the [shared acceptance gate](STAGE3_COLD_RECOVERY_REPORT.md). No production
source, recipe, fee, clock, margin predicate, wheel or session changed. Five
financial intents remain; three original cases remain unrun. Accounting PASS
and behavior FAIL remain separate.

## Independent Reproduction

The reference uses Python `Fraction` and integer half-even rounding, not native
sizing, fees or accounting. It supports the literal multiplier-one spot-buy
case and two quote-budget modes; it is not a replacement financial engine.
Packet transport is reused to read supplied facts, not to calculate expectations.

| Quantity | Independent result | Original saved fact |
|---|---:|---|
| Fee-inclusive budget | 200,000,000,000 counts = 2,000 USDT | Same |
| ETH fill | 5,251 lots = 0.5251 ETH at 3,807.03 | Same original report |
| Principal debit | 199,907,145,300 counts | Same consumption after fee separation |
| Fee debit | 79,962,858 counts = 0.79962858 USDT | Same original fee row |
| Total consumption | 199,987,108,158 counts | Same cumulative report |
| Remaining budget | **12,891,842 counts = 0.12891842 USDT** | Same working leaves |
| One lot at reserve price 4,785.34 | **47,872,541 counts = 0.47872541 USDT**, including fee | Sealed terms |
| Affordable reserve-price completion | **0 lots** | Reaches the native zero-completion branch |

Currency quantum is1e-8USDT, lot0.0001ETH, tick0.01, fee0.0004. Principal/fee
round separately. The original budget's exact maximal affordable size is5,251
lots; the reference does not merely assume that the observed size fits.
The cold proof binds request SHA-256
`675bd04ff1f153c7440a94e81ff1b6a62ce3b8f7b5e522e3d430d887c39c128c`,
ETH fill report3 and BTC rejected report4, with masks, fee/task identities and
chronology checked. The rejection is `pending order risk completion is untradable dust`.

At a hypothetical eligible price of1,000USDT/ETH, one lot costs **0.10004USDT**
with fee; two cost0.20008. The same remainder funds **one lot**. This is a
counterexample inside the price bounds, not a new historical opportunity/trade.
Thus zero at reserve price is **not permanently untradable demand**. Auto-cancel,
false completion or a cached permanent exemption would change lifecycle semantics.

## Source Diagnosis

- [Sizing](../../../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs)
  converts remaining quote budget at the supplied price and exact lattice.
- [Risk completion](../../../rust/crates/quantbt-engine/src/account/carry/orders/risk.rs)
  excludes the current candidate, then rejects another working zero-lot completion.
- [Resource sizing](../../../rust/crates/quantbt-engine/src/account/carry/orders/resources.rs)
  already skips zero lots. A fill can release its old reservation and create none
  when remaining required resources are empty. Do not assume dust is still reserved.
- [Opportunity fills](../../../rust/crates/quantbt-engine/src/account/carry/orders/fills.rs)
  and [depth fills](../../../rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs)
  stage actual effects, perform fresh risk/financial preview, then commit.
- The [envelope](../../../rust/crates/quantbt-engine/src/account/risk/envelope.rs)
  enumerates ordered fixed-price subsets. The [existing contract](../q121-08/work-journal.md)
  does not certify all execution permutations, partial paths or every band price.

This establishes an overly restrictive zero-completion boundary for this shared
shape, not incorrect ledger totals. It does not prove BTC passes every other
risk check or that removing the blocker alone yields four fills; native proof
and fresh acceptance remain required.

## Recommended Narrow Contract

Use an internal typed disposition, e.g. `ExecutablePacket` versus
`NoOpAtReservePrice`, not a new public endpoint/enum. Do not submit empty
`RiskCommitmentV1` packets or relax their public validation.

Initial scope: valid non-reduce-only spot buys using quote-notional or
fee-inclusive quote demand, resolved fee role, nonnegative quote-notional
fees/zero minima. Other fee/product shapes stay fail-closed until qualified.

1. Resolve/validate effective rules, binding, account, budget, price, exact
   lattice and fees first. Validate any existing reservation's token/physical
   owner independently of packet construction; legitimate other accounts are
   not invalid, but their tokens cannot fund this one.
2. Prove a positive first exact-lattice block fits within the lot cap, has valid
   finite nonzero notional and successful fee/budget arithmetic, and consumes
   more than the remaining budget. This distinguishes affordability-zero from
   overflow, subquantum rounding, cap/lattice errors or missing rules.
3. For that proved zero only, contribute no hypothetical fill **at the fixed
   reserve price**. Do not change actual holdings/debt, budget, reservations,
   lifecycle/priority, cancel clocks, fees/fee volume, IDs or feedback. Preserve
   an existing reserve if present; create none when absent.
4. Count **all logical working commitments**, including no-ops, plus the candidate
   against eight slots. Seven pending plus candidate remains the maximum. A
   bare `continue` using only executable-packet length would weaken this limit.
5. Use dense executable masks and consistent candidate/reduce-only bits. Keep
   nonzero packet order and existing risk profiles/scenarios, fees, shortfall
   and transition predicates unchanged. No new tolerance, credit, collateral,
   liquidity or forecast-PnL offset.
6. Never persist a risk exemption. Every later opportunity/depth fill, amend or
   effective-rule update recomputes eligibility/demand and runs full current
   risk plus native spendability before commit. Newly tradable dust can still
   reject for currency or margin without postings/liquidity consumption.

Reduce-only zero, lots-demand zero, unknown/ambiguous fees, unqualified foreign/
rebate/minimum-fee profiles, malformed ownership and arithmetic errors remain
fail-closed. New zero-sized candidates retain their admission minimum checks.
An actual partial fill's lattice must not be confused with the original order
size minimum. No rounding up, auto-cancel or pretending pending exposure is filled.

### Conditional Identity Proof

For legitimate no-op `I`, `I(S)=S`. Project each logical subset mask `m` onto
the nonzero executable bits `pi(m)`. Before/after-candidate states are identical
in the two representations, so any unchanged risk function/transition predicate
returns the same result; duplicate states add no economic information.

The proof requires **no hidden reservation, fee, lifecycle or ownership effect**.
It does not authorize replacing failed operations with identity, omitting unknown
facts, or claiming arbitrary-price/path safety. This changes acceptance of a
previously rejected valid shape: a correctness change requiring review, not a
pure-performance or global-margin-equivalence claim.

## Alternatives Rejected

| Alternative | Problem |
|---|---|
| Bare zero-lot `continue` | Can bypass capacity/validation or hide non-budget arithmetic failures. |
| Auto-cancel/permanent dust | Repricing counterexample; changes resource/lifecycle/feedback. |
| Round up one lot or zero the budget | Invents unaffordable/off-grid execution or erases requested demand. |
| Reorder policies, GTC-to-IOC, new bands/budgets | Changes the registered experiment. |
| Skip joint risk/use available cash as substitute | Weakens the account risk contract. |
| Require all-price untradability | Observed remainder fails that condition; broader proof is separate scope. |

## Implementation And Native Test Handoff

Prefer a small private classifier under `carry/orders/risk/`; do not grow a
parallel account engine, public schema, endpoint or alpha-specific workaround.

| Gate still required | Positive and negative witnesses |
|---|---|
| Rust classifier | Both quote modes; first-block proof; overflow/subquantum/cap/lattice/malformed budget remain errors. |
| Ownership/resources | With/without reservation; missing/wrong-owner tokens reject; no state, reserve, ID or fee-volume mutation. |
| Subsets/capacity | Interleaved no-ops/nonzero packets; dense candidate/reduce-only bits; eight pending plus candidate rejects. |
| Risk invariants | Existing MM/IM/currency shortfall/reduce-only controls unchanged; stale/missing risk observations block. |
| Later fills | Repricing can enable dust; fresh risk/spendability succeeds or rejects without postings/depth consumption. Opportunity and depth paths both tested. |
| Artifact/public | New exact local source/wheel identity and cold/public consumers; preserve old wheel and FAIL receipts. |
| Shared acceptance | Fresh unchanged-recipe base/adverse family/generic accounts: full accounting, behavior and parity; no positive-PnL requirement. |

The existing failed shared packet cannot acquire BTC fills through cold recovery.
Full shared base/adverse facade qualification needs **four fresh accounts**;
five old plus four new equals **nine**, beyond the old eight-session grant.
Any campaign needs explicit successor admission/cumulative ledger, new wheel
pins and measured build/resource forecast. Neither patch/build nor those runs
are authorized by this design-only approval.

## Results, Resources And Limits

Evidence: `.maturin/q121-16-4/attempt-001/stage3-native/`.

| Receipt | Result |
|---|---|
| `commands/tests-04` | 649PASS; one pytest iterator-parametrization deprecation warning retained. |
| `readback-dust-design-01` | Independent counts match original packet; zero boundary violations/native imports/sessions/restores/build/HTTP. |
| `commands/tests-05` | Final **649PASS**, zero warnings/errors/skips; only test iterator materialized as tuple. |
| `cleanup-03` | Host cleanup of registered inactive test scratch; native extraction stayed absent. |

New controls cover rounding ties, both budget modes, one-count affordability,
coarser exact lattices, small exhaustive checks, invalid inputs, repricing,
subset projection including rejected nonlinear-risk controls, and logical slot
capacity. These are **pure reference tests**, not native parity tests.
The mathematical/analysis tools and packet inputs did not change between
cold analysis and final tests; source manifests differ only in the test tuple.
Final test manifest SHA-256:
`acb67f237804becb116b365ef74ab95d8aa396ff9530b7fb8462cac7e68067ac`.
Older native receipts are preserved, not recertified against new research tools.

Independent read-only review checked conditional identity, capacity, ownership,
arithmetic-zero reasons and future-fill guards; delegate closed with no edits/
tests/build/import/network. Review is not an implementation certificate.

[Cleanup](../../maintenance/Q121_16_4_STAGE3_NATIVE_CLEANUP.md):161hostPIDs,
8,111protectedfiles, zero busy/mismatch; only inactive test scratch removed.
Observed free-space delta **41,283,584bytes**, not attributed solely to directory
size. Scratch0, retained100,519,936bytes below128MiB, peak testRSS160,088,064bytes.
Charged180.185728/1200seconds through cleanup, incremental35.158171seconds below
300; final metadata additive. Data/artifacts/evidence/envs and five intents stay.

**Next approval:** this narrow contract and production implementation scope;
native tests/build/fresh pilots need their own prospective admission. Shared
behavior remains blocked, no production fix applied and Q121-16.5 not started.
