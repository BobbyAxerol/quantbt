# Basket And Triangle: Stage 1 Pure Gates

Status: **PASS_PURE_STAGE1_NOT_FINANCIAL**. Q121-16.4 remains open.
Owner approval covers code and pure/source gates only. No new native import,
restoration, financial session, build, HTTP, optimizer, CI, push or release.
Read the [phase](../../../upgrade/implement.md#q121-16-4),
[grant](stage1_pure_admission.json), [inventory](STAGE1_PURE_INVENTORY.md),
[recipe proposal](REMAINING_FAMILY_PILOT_PROPOSAL.md) and
[authoritative guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12).
Guide sections 6-7, 9, 12, 14-15, 38-40 and 42 govern units, rights and claims.

## Implementation And Ownership

Source, request construction, policy, cold checks, independent arithmetic,
valuation and bounded qualification have separate modules under
`tools/q121_runtime/spot164_*.py`. No production/Rust/default/endpoint changes.
Both families lower to existing native package primitives, not a Python account
or matching engine. Immutable source preparation is reused by all four cases;
the policy has no Python callback per bar and no dependence on future prices.
No performance improvement is claimed before matched native measurements.

- Basket: one 20,000 USDT wallet, total 2,000 notional before fees, ETH/BTC/SOL
  40/30/30 weights and fixed priority. Exits depend on actual net entry output,
  not requested quantity. Missing data at decision blocks construction rather
  than renormalizing weights. The adverse fixture instead removes SOL's later
  execution opportunity and limits exits to quarter-capacity, preserving residuals.
- Triangle: seven fixed daily USDT -> BTC -> ETH -> USDT plans, first-leg
  fee-inclusive budget 200 USDT. Each downstream node uses predecessor net
  output in the correct currency; retries cannot replenish that allocation.
  The adverse fixture limits first-leg capacity to 100 USDT equivalent and omits
  the last sell opportunity. Dust/ETH residual is not automatically unwound.
- Decision is 00:00 +1 ms; only the prior completed hour is in its view. First
  execution is 01:00. Triangle opportunities arrive at +0/+1/+2 ms while their
  source economic time stays 01:00; no artificial freshening. Risk frames carry
  original price clocks. Market IOC templates contain no future-open limit price.
- Quote-paid fee is 0.0004 per fill, explicit quanta 1e-8 and binding-specific
  lot/tick grids; all capacities, execution availability, fees and gross-risk
  IM100%/MM5% are modeled, not observed venue execution or historical filters.
  USDT is its own reporting unit, not an assumed USD peg.

## Actual Qualification

| Gate | Result / supported scope |
|---|---|
| Pure tests, final source | **134 PASS**, 0 failed/error/skipped; 2.59 s pytest |
| Source custody | Original selected-week receipt/pin hashes match the grant; 11 original pins rechecked |
| Real source | 195 hourly rows each for ETHUSDT, BTCUSDT, SOLUSDT, ETHBTC; exact original ticks, no fill/substitution of gaps |
| Prefix/ownership | Future open/close/custody mutation cannot change earlier permitted views; command plans do not embed future prices; frozen nested inputs |
| Structural contract | Four strict typed envelopes/family bindings validated, not executed |
| Arithmetic | Literal supplied-fill triangle, partial/capped output, fee currencies, half-even ties, floor/dust, exhausted/duplicate resource debit |
| NAV oracle | Basket 149.20 literal includes available 28.80 + reserved 40.40 + inventory 80; stale/future/missing FX rejects |
| Execution denial | Native/runtime import, network/process attempts fail-sticky; actual final child violation count 0 |
| Custody | Earlier 16 pilot +4 control +9 long-campaign intent sets unchanged |

These literal tests do not certify a new actual fill or a native reservation,
liquidity-depletion, risk-admission or receive-time outcome. Those remain pilot
obligations. Separate tests distinguish available cash from reserved equity and
resource output from requested size; no standalone per-leg account curves are
summed as a basket.

The first command retained **11 failures /123 passes**: the builder's adjacent
command/order IDs overlapped native-reserved retry ranges. Template IDs now use
disjoint 256-wide ranges. `tests-01` stays FAIL_RETAINED with zero denied-operation
attempts; it is not relabeled a financial/native error. `tests-02` and preflight
use the identical final source manifest. No native account was started to debug it.

## Sealed Requests And Conditional Capacity

| Family / case | FX events | Opportunities | Plans / trade nodes | Risk updates | Canonical bytes |
|---|---:|---:|---:|---:|---:|
| Basket base |507|6|1 /6|2|166,730|
| Basket adverse |507|5|1 /6|2|166,439|
| Triangle base |338|21|7 /21|21|155,784|
| Triangle adverse |338|14|7 /21|21|153,754|

Full canonical requests are retained losslessly with hash/length references,
not just terminal summaries. The gate binds all request and family-spec hashes,
decision views and their fingerprints. No native output packet exists yet.

One shared cumulative clock ceiling is 10,000; eight explicit grid rows and no
external flows imply conditional `S <= 10,010` if the clock completes. Basket
has at most 9 conceptual cells/snapshot (90,090 total), triangle 7 (70,070), both
within requested V1 12,000 snapshots /1,000,000 cells. Numeric history upper
bounds are 5,675,702 and 4,554,582 bytes respectively. This bounds output of a
successful complete clock; it does **not** prove that generated work fits the
clock or that all price/risk/native states remain valid. Native reports/packages,
headers, copies and compression are additional; no silent V2 switch is permitted.

## Cost, Evidence And Cleanup

Guard wall seconds: failed tests 3.548601, final tests 4.089456, source preflight
2.060637; total **9.698694 /600 seconds**, including the failed attempt. Source
parsing/building inside preflight is 0.445146 s. Peak measured owner-tree RSS is
145,203,200 bytes, peak scratch 409,600 bytes. These are pure qualification costs,
not native runtime or speedup measurements.

Evidence root: `.maturin/q121-16-4/attempt-001/stage1-pure/`.
Final tests: `commands/tests-02/`; preflight: `commands/preflight-01/`.
Gate SHA-256: `aba6d7a7ec2703a4aeb501ee8175973ea0979a6ba79201886a08feae144469ed`.
Final source manifest SHA-256:
`3c736aa42ece93951e5ad180a77109648c2af0f7e42947071fa09c73c8a21cd2`.
Market custody identity:
`1e7ee48e60b00d661da973fbdba47ba6b3f7f28d72238cebe426e08572d2f7af`.

[Host cleanup](../../maintenance/Q121_16_4_STAGE1_PURE_CLEANUP.md) checks 168 PIDs
and 6,912 protected files, zero busy owners/mismatches. Only registered inactive
pytest scratch is removed; observed free-byte increase 880,640 is a filesystem
measurement, not the 409,600-byte scratch size. Retained at check 59,314,176 bytes
is below 96 MiB target/128 MiB cap. No service/environment/data/artifact/evidence
removal. Operational cleanup does not waive any financial gate.

## Next Decision

[Eight native pilots](STAGE1_NATIVE_PILOT_PROPOSAL.md) require separate owner
approval, qualified cold packet/oracle wiring and exact-artifact restoration
before execution. Public family/generic parity, full native accounting/residuals
and actual fill/activity counts are **NOT_RUN**, not inferred from pure tests.
Pair/cross-venue/shared/calendar and the accepted option/receipt data blockers
remain separate. Basis/financed-carry 8/20 activity remains owner-accepted
INSUFFICIENT without retuning. No full Q121-16.4 PASS or 16.5 activation.
