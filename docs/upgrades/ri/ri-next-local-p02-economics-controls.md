# RI next local phase 2 — Original fees, sizing and funding

This phase reads the public P-TA Mode 4 archive and one original Q121
funding account. It verifies current fee and sizing preparation and seals
the reconciliation on Q121 /59 `7303f3e`, RI `3fd7545` and candidate
`78daf16`. Q121 owns action, fee and cash booking. RI owns the retained
comparison. The shared plan hunks were disjoint.
[Approved phase](../../../upgrade/implement.md#ri-next-local-p02-economics-controls) ·
[Guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) ·
[Machine receipt](ri-next-local-p02-economics-controls.json)

| Control | Observed |
| --- | --- |
| Public fee alias | Legacy round-trip `0.0008` and explicit one-way `0.0004` both resolve to one-way `0.0004`. The explicit rate takes precedence. |
| Original P-TA entry | Both original arms contain the same 2,000 USD entry at 18:00 UTC on 2 January 2022 and charge 0.80 USD. The matched stop at 19:00 UTC charges 0.790137506 USD on its actual exit notional. |
| Full retained fees | The applied arm contains 631 fills and 505.04081531 USD in fees. The same-pool native-selection arm contains 677 fills and 541.53137098 USD in fees. Each sum reconciles to its original account fee path. The two arms use the same execution economics and have distinct recorded decisions. |
| Typed fraction basis | 1,000 USD opening equity times a 0.5 allocation and a 1.0 entry fraction gives 500 USD and 0.5 contracts. Reducing the entry fraction to 0.5 gives 250 USD and 0.25 contracts at a price of 100 and multiplier of 10. |
| Native funding | The estimate at clock 9 and entitlement at 15 post zero. The entitlement reaches the client at 19. The payment at 20 posts +20 native counts and links the original entitlement. The owner account closes at NAV 992. Repeated cutoff reads reproduce the original receipt. |

The compact P-TA result has no retained fills. Both audit arms were
pinned by the original merged archive manifest before their fill rows
were read. The 500 USD historical producer's Rust and Numba/reference
parity, exact request fingerprint and 1050 terminal value were retained.
The 250 USD check covers preparation, with its original matched fill
still open. The settled funding case uses a different account and
contract from the funding-disabled P-TA audit. A matched cross-route
financial comparison requires original compatible inputs and outputs.

Source, wheel and wheel rebuilt from sdist each pass 33 affected cases.
The funding and economics payloads match byte for byte across all three
targets. First intake selected the request manifest in place of the
merged archive ledger. The correction was recorded before execution.
Cleanup verifies 113 protected paths, leaves zero scratch and observes
103,424,000 additional free bytes.

- Q121 and the original study owner own the missing 250 USD fill and
  historical cross-route original request/journal. The gap keeps the
  250 USD financial and wider parity gates open.
- RI owns broader currency, rate and sizing combinations. The local
  read-side scope is ready for review, with phase 3 already approved.
- Holdout, new financial replay, CI, merge and release retain separate
  approvals. This phase uses zero replays and zero optimizer asks.
