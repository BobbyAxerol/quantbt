# Full native linear expiry can close a physical action

The V6 report previously expected a received order exit for each action.
A linear future whose entire position expired was held open despite a
native four-lot close, a paid claim and complete FX receipts. In the
original isolated and pooled cross controls the order matcher had only one
order fill. That exit belonged to Beta. Alpha's product receipt supplies
its own exit evidence.

V6 now joins the original expiry operation and position posting to the
linear product profile, paid or outstanding claim and exchange event. A
corresponding account feedback dispatch must carry the same physical owner.
The latest delivered obligation determines completion. An action that is
already flat at expiry needs another qualified exit to count. The report
uses `financial_action_receipt_frontier_v1` from the exact Rust artifact
qualified in the [funded product report](PHYSICAL_ACTION_PRODUCT_FUNDING_REPORT.md).

| Observation | Actual completed receipts | Net PnL | Fees | Funding cost | Win rate |
| --- | --- | ---: | ---: | ---: | ---: |
| 29 | Alpha 29, Beta pending | 135 | 1 | 18 | 100% |
| 35 | Alpha 29, Beta 33 | 39 | 8 | 18 | 50% |
| [33, 35] | Beta 33 | −96 | 7 | 0 | 0% |

Alpha enters four lots at 100. The official final fixing at 105 realizes
20 settlement counts. Actual funding and its correction total −8 settlement
counts. The actual conversion sells the resulting 112 at 3 for a fee of 1.
Cash ends at 1,335 and Beta ends at 1,104. Both positions and foreign cash
are flat. When the expiry feedback is instead received at 34, Alpha stays
open at 29 despite seeing the FX at 29 and closes at 34. A flat-on-expiry
control contributes no outcome from the expiry.

The source, core wheel and wheel rebuilt from sdist each pass 64 maintained
native cases and 3,319 strict regressions. The exact native artifact has
1,035 verified Rust tests and 12 ignored. Readback compares all original
financial audit sections and receipts across 12 candidate and four incumbent
books. The first reader compared process-local owner IDs directly. The final
reader verifies the owner ID against each book's header and receipt frontier,
then compares the accounting rows across books. It starts zero owners and
replays zero fills.

This evidence covers the named native recorded two-owner profile and its
explicit interval. General expiry-only requests without recorded order
ingress, package ownership, imported lifetimes across owners, arbitrary
venue liquidity/margin/hedge and the prior external custody gaps remain OPEN.
CI, release and default promotion await owner approval.

Verified local cleanup released 48,095,232 observed bytes. The superseded native extraction is recoverable from its exact retained wheel.
