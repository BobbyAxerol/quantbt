# Declared quantities and causal close ingress: source checkpoint

26 November 2026, Asia/Saigon. [Admission](QUANTITY_LEGACY_COMPLETION_ADMISSION.md)
continues the [six-group program](SIX_WORKSTREAM_COMPLETION_ADMISSION.md).
This is a Python source checkpoint. Current distributions, actual Rust policy
transport, installed consumers and cross-feature acceptance remain pending;
**all six broad groups remain OPEN**. No CI/release/default promotion occurs.

## Confirmed defects and repairs

| Original witness | Defect | Source repair |
|---|---|---|
| Buy .1, add .2, reduce .3 | Floating inventory residue prevents episode/cycle closure. An old safety can actually fill after the intended full close/new cycle. | Apply the declared instrument lot lattice to physical inventory, owner lots and committed journal quantities before lifecycle decisions. Zero-step instruments retain real small positions. |
| Integer lots at identical 100.6 prices, zero costs | Direct weighted-average arithmetic reports a positive closed PnL and one win for a flat trade. | Stable incremental entry basis preserves identical execution prices exactly. No win-classification epsilon; a real one-ULP profit remains positive. |
| .3 entry, three .1 capacities, step .001/minimum .1 | Floating final leaves fall below the minimum and reject a valid last lot. | Normalize executable lots before minimum/fee/margin checks and cumulative quantity/leaves/VWAP. |
| Positive unconstrained partial leaves below 1e-12 | A global threshold marks a still-working order terminal. | Exact positive leaves remain working; declared-step arithmetic is normalized first. A 1e-12 request at price1e12 now fills both 5e-13 parts. |
| Positive target5e-13 at price1e12 | Global target-satisfied tolerance cancels material demand at zero inventory. | Require exact zero delta, with explicit instrument lattice retained in the existing matcher. |
| Prepared compiled-tape scalar score | Command compilation does not transport instrument rules to later account/owner/leaves state. | Existing score method accepts the audit path's instrument/quantity keywords and passes them to the same account owner. Frozen legacy defaults stay unchanged; new legacy scalar constraint requests refuse explicitly. |

Five original failed complete quantity accounts remain FAIL, including the
actual stale-safety execution and false flat-price win. Their named financial
successors and additional short/partial/funding/TP/gap-SL/other-owner controls
use literal fills and cash/fee/funding/position oracles, not equity-step winrate.

## Explicit causal legacy migration

`CloseIngressOHLCV1` selects the additive immutable clock
`event_lifecycle_v5_close_chronological` (code5). It reuses the V4 market,
path walker, matcher, margin, inventory and single account. Existing V2/V3/V4
bundles and defaults remain exact.

Standing orders traverse the declared OHLC/OLHC path. At close, expiry,
funding and maintenance precede standing close-order matching and new command
ingress. New entry, limit, stop and protection orders can see only the
remaining close point. They cannot reuse the earlier high/low, trigger or
liquidation extreme. This is a declared modeled sequence, not observed ticks.
Object callbacks remain close observations scheduled for the next eligible bar.

`migrate_legacy_order_commands` requires the source V2/V3 clock and explicit
`timestamp_role`: `effective_bar_label` preserves an already effective label;
`observed_close` schedules the next eligible label. V2 migrates to close
ingress; V3 to V4 open ingress. Source commands, original clocks, canonical
calendar and initial/outside dispositions are retained. Arbitrary old signal
strategy causality is not inferred, and an effective command is not shifted twice.

Owned DCA with a predeclared reference and quantities supports the new close
profile through its existing factory. `PortfolioConditionalV1` accepts either
open or close profile; units/notional/weights use the actual eligible price/NAV
and owner inventory, and offset limits freeze the desired units at first sizing.
The new close profile currently requires explicit Python. Actual Rust close
transport is not qualified by this source lane. Native optional-engine vertex
profiles retain their separate clocks, fees, lot and financed-envelope contracts.

## Verification and retained failures

- Affected pure regression: **1196 PASS** before the final root export-only
  addition; the final source gate/receipt records the checked current count.
  Architecture, generated bundle and documentation gates are separately required.
- **45 financial invocations**, including43public simulate calls and2existing
  internal scalar calls:44actual Python accounts/44complete returns; one
  public preparation rejection happens before an owner exists.
- **38 original oracle PASS returns plus one cold oracle revision**. Seven
  original FAIL records remain: five quantity behavior failures, that pre-owner
  rejection and a funding fixture's incorrect episode count. No successful
  completed account is replayed.
- The funding fixture correctly exits to physical zero before beta enters,
  closing one net-1.2 episode. Its original money/owner expectations were right;
  the zero-episode oracle was wrong. Only a separate cold oracle is revised;
  the original raw return and FAIL are unchanged.
- New close controls cover both paths, prior-entry extrema and liquidation-low
  exclusion, standing-stop/new-cycle order, future limit/stop-limit execution,
  DCA actual VWAP, funding ownership, callbacks/future mutation, portfolio
  bases/limit/small target, exact expiry and genuine future gap/funding liquidation.
  Non-fill liquidation does not manufacture an exit fill or closed trade.
- Public score and prepared scalar controls retain the saved audit economics;
  omitted outcome journals leave closed-trade/action authority unavailable.
- Cold readback disables account execution and checks **142 retained raw
  packets**, including98 inherited Nautilus/Python packets, all own complete
  returns and retained failed behaviors. Historical generations keep their
  original applicability; this is not142passing current-backend accounts.

Source/test/constructor failures, costs, logs and earlier generations remain.
One close financial generation was reconstructed byte-for-byte against its
entry SHA pins, genuine lane preimages and unchanged bytes; it is explicitly
not called an earlier filesystem snapshot. Other named snapshots are genuine
current captures. Exact financial-generation joins accompany the private lane.

## Remaining acceptance and custody

Private lane `quantity-legacy-04` retains entry/preimages, exact rosters,
supervised command seals, originals/FAILs, source snapshots, cold reductions
and source/artifact joins. Full inherited SHA reads around host PID/FD/maps
reviewed retirement of only the two admitted inactive scratch roots are
required before local commit. Cleanup figures are published only from that
receipt; no cache/environment/source/evidence/history deletion is inferred.

Rust ownership/adaptive/portfolio/close/capacity transport and actual native
qualification follow in their own finite lane. Current wheel/sdist/native
artifacts and exact installed joins remain unbuilt. General carry-in,
corrected-fill lineage and async settlement/action authority keep their prior
OPEN clauses. Neither these controls nor equity statistics close those gaps.
Original181selected/3accepted limits/126OPEN,16.6closed,R05INCONCLUSIVE and
whole16.7/16.8OPEN remain unchanged.
