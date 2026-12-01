# RI-02/04 canonical flow, FX and economics

Phase 3 qualifies the opt-in `CANONICAL_FLOW_FX_V1` profile through
the existing Quick preflight, analysis and dossier routes. APF owns
the cash boundaries, FX availability and unit NAV via the shared
reporting reducer. RI binds the exact original account periods and
produces the state tables. It retains the individual canonical row
reasons and preserves independent capital-segment drawdown.
[Phase](../../../upgrade/implement.md#ri-next-p03-flow-metrics) ·
[Public usage](../../diagnostics/RI_QUICK_DOSSIER.md#canonical-flow-and-reporting-fx)

| Control | Original-account and RI result |
| --- | --- |
| USD explicit flows | Mid-period USD 50 deposit and later USD 10 withdrawal. The opening period's unit return is (0.9 × 1.1 − 1). The episode retains the intra-period 10% drawdown at the flow boundary. Total attributable observed PnL is −140 USD, with closing capital zero and terminal simple return −100%. |
| EUR to USD valuation | Constant 100 EUR native equity initially values at 100 USD, then 120 USD. The first move gives +20 USD and +20% reporting return. Two subsequent stress intervals have stale FX or stale valuation and retain missing observations. A missing FX tape still permits independently qualified occupancy. |
| Deficit then recap | The first path reaches −20 and −30 before the declared USD 80 recapitalization. The new path starts at 50 and ends at 55. It qualifies a separate +10% interval, with the intervening period explicitly excluded from return stitching. |

The source, direct wheel and sdist-rebuilt wheel each passed 119
targeted cases. The three reports are byte-identical across targets.
The Python memory and directory paths, CLI output and public APF
canonical comparator agree. All four files from the original no-flow
Quick dossier reproduce byte for byte. The test accounts are original
synthetic records and the RI projection starts zero financial replays.

The synchronized candidate uses Q121 /48 `170a598`. Q121 owns
committed native risk FX, which uses its own native transport. This
phase adopts the existing APF evidence normalizer and its own
availability rules. Cleanup cleared the scratch for both source
checks and the isolated package. Final cleanup verified 123 paths, left
zero scratch and observed 101,584,896 bytes of additional free space.
Q121 /49 `4ec2901` became terminal before the RI commit. Its native
price-authority change leaves the APF reducer and clocks intact. The
affected source roster passed 52 cases on an isolated /49 integration
and reproduced all three report hashes. Its cleanup verified another
97 protected paths, left zero scratch and observed +34,811,904 bytes.
[Machine receipt](ri-goal-p03-flow-fx.json)

RI owns the opt-in read-side route. No approval remains for this
phase, and phase 4 has advance approval. Broader valuation profiles,
mixed roles, additional numeraire/FX conventions and original cash
settlement or action populations retain their gates. Omit the profile to
use the original Quick request and formats.
