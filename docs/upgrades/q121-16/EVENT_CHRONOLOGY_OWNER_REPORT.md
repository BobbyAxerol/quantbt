# P0 Existing-Owner Chronology Result

18 November 2026 UTC. **PRIVATE_PYTHON_OWNER_CONTROLS_PASS / PUBLIC_P0_OPEN**.
Baseline `444ec81`; follow the
[registered admission](EVENT_CHRONOLOGY_OWNER_ADMISSION.md) and
[approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Machine proof, full account references, work and cleanup are in the
[current index](event_chronology_owner_result.json).

## Actual Change

The existing Python reactive account now has an internal explicit
`ChronologicalOHLCV1` branch. It marks actual carried inventory at open, checks
maintenance before commands, follows declared joint OHLC/OLHC segments using
first crossings, and uses the current point for admission, equity and margin.
Children cannot consume an earlier extremum. Conditional IOC/FOK waits for
trigger; a stop-limit may remain triggered but unfilled. Limit slippage cannot
violate the limit. Each fill has a maintenance recheck before the next fill.

Close-price arrival risk is inclusive and precedes close settlement; a funding
credit cannot revive a liquidated account. A solvent close expires due orders,
settles funding, checks maintenance and then matches due close fills. Funding
entitlement uses actual inventory, not the requested target. The version is
explicitly last-price/gross-cross/netting and modeled-path/full-eligible-quantity;
not observed intrabar ticks, order-book capacity or exchange liquidation.

A read-only review caught two source defects before controls: inconsistent
slippage/IM admission and a discarded risk crossing exactly at close. They
were corrected before sealing; their independent witnesses are included.
There was no executed financial failure or account retry in this lane.

## Evidence And Amounts

62 named cases PASS: 59 financial test nodes creating 61 unique tiny owners,
and three pure profile/limit cases. All 61 owners completed and were captured
in full before financial assertions, excluding only the nonserializable sizing
function. The two extra owners come from paired future-close mutations.
49 existing arithmetic regression cases and architecture also PASS.

| Opening Control, Both Declared Paths | Final Equity | Actual Fills | Required Disposition |
| --- | ---: | ---: | --- |
| Long/short open100, later adverse wick | 998.48 | 2 | Exit at solvent open; no future-wick liquidation |
| Long open80, negative free IM | 618.632 | 2 | Valid reducing exit; fee total1.368 |
| Short open120, negative free IM | 618.328 | 2 | Valid reducing exit; fee total1.672 |
| Long47.6 / short151.9, positive equity below MM | 0 | 1 | Opening liquidation, no privileged exit |
| Long40 / short160, negative equity | 0 | 1 | Opening liquidation |
| Calm long/short open100 | 998.48 | 2 | Same economic result without adverse path |

The 61-owner roster includes20 opening geometries,4 child-suffix,4 stop-limit,
8 conditional-TIF,6 risk/order crossing,6 funding/expiry,1 funding-liquidation,
4 future-close,2 joint-symbol,2 post-fill-risk,2 frozen-legacy and2 admission
edge controls. The latter distinguish equity49.01 from IM49.5 after a proposed
0.99-contract buy with1% slippage, and reject that increase without a fill.
The close-crossing control liquidates before a later funding credit.

Cold readback verified all61 archive hashes and complete attribute censuses,
fees/turnover/funding, and terminal inventory. Independent linear MTM identities
reconcile nonliquidated accounts; new-profile liquidations independently satisfy
E<=MM at the recorded path/open/close point before the declared zero projection.
The two legacy controls retain the old whole-range liquidation convention;
their terminal-close diagnostic MTM is NOT an equity-at-liquidation witness.
The raw cold table's generic `pre_liquidation_or_terminal_equity` label was too
broad for those two rows. The current index corrects the label and explicitly
identifies price basis, retaining the original table unchanged. No account or
financial arithmetic was rerun to make this metadata correction.

## Limits And Next Required Work

- This is actual execution in the existing private Python owner, not another
  unconsumed arithmetic helper, but NOT public/static/Numba/Rust qualification.
- Public V2/V3/defaults/registry and old wheels are unchanged. Legacy result and
  score adapters explicitly reject this internal profile rather than label it
  V2/V3. The original eight public counterexamples remain historical unresolved
  public-route witnesses until the corrected version reaches those consumers.
- Opening clocks and OHLC/OLHC choice are mandatory. Mark/index, off-boundary
  expiry and non-close funding are unsupported here; do not infer equivalence.
- Public corrected contract/plan/pre-command sizing, static/compiled/Rust paths,
  canonical trigger/phase traces, reset/rollback/retention and installed proofs
  remain required. P1 multi-TP, P2 venue profiles and P3 WFO continuity remain.
- No optimizer, market study, native/JIT, wheel, CI/release or speedup claim.
  Existing16.7performance/telemetry/Carry/soak and16.8work remain open.

## Resources And Custody

Five serial guarded commands used15.500673seconds; max sampled tree RSS
182,009,856B, not a current-image HWM or engine-only benchmark. Full captures,
source preimages and old evidence stay. Only this lane's inactive scratch may
be removed after host ownership and protected hashes are checked; actual
cleanup/free-byte/inode measurements are in the current index. The protected
plan preimage is exact Git content plus the existing owner hunk, reconstructed
to the parent hash, not original filesystem metadata. No cache/data/alpha/
environment/global evidence deletion or historical dedup is repeated.
