# Atomic multi-fill corrections in the native account

The Rust account exposes `FinancialAccountV1::preview_correction_group`
for an explicit group of actual fill corrections. Members replace distinct
committed roots, carry their original economic identities and share one
known source cause and knowledge timestamp. The account builds the revised
ledger with all replacements in economic order, then checks any release and
reserve operations against the resulting book. A caller commits that
preview through the existing account transaction boundary.

The as-observed journal retains every original execution and every correction
with its own fee lineage. The net balance and position postings for the
group are attached to its last declared correction. Reservation adjustments
retain their own operation IDs. The revised audit lens reconstructs the
economic roots, including any retained fee on a void. One accepted group
advances the account generation once. An exact ordered retry posts no new
effects. An altered group or an incomplete retry is refused.

| Native control | Verified accounting |
| --- | --- |
| Two one-lot linear exits revised to one two-lot exit and a void | The first revision alone would leave a later sell against zero inventory. The combined correction closes exactly two lots with realized native PnL 2,000, fees 7 and Available 101,993. |
| Two spot sales revised to an earlier two-lot sale and a later void | The first revision alone produces an inventory shortfall for the later sale. The combined correction ends with base 0, quote Available 101,996 and no shortfall. |
| Reservation after the linear correction | A reserve of 102,000 is affordable on the original book and fails on the revised book. The failed preview preserves the complete original history. A reserve of 101,900 commits together with the corrections, leaving Available 93. |
| Precommit faults, decoded account and exact retry | Faults leave the previous state intact. Checkpoint readback preserves both audit lenses and the group. A preview from the original owner is stale after restore. |

The linear controls cover Score, Compact and Audit retention. The Rust
engine passed 1,039 tests with 12 ignored. Product accounting passed 47
and the Rust recorded-order integration suite passed six. The newly built
native wheel and the exact existing /109 core wheel passed all 398
selected installed regressions. A fresh installed process read six
existing order checkpoints and matched the preceding receipts.
Temporary build, test and restore paths were absent at closeout. Both
custody reads matched all 1,384 pinned files. Historical full artifact
custody remains open.

This verifies the Rust financial-account boundary. The public
`recorded_orders` multi-fill input, its lifecycle quantity validation and
the shared client receipt are still open. General outcome/import/restore,
native margin, partial liquidity, async, FX and hedge remain open beyond
the profiles with current evidence. Q121-16.7 and 16.8 remain open. CI
and release await approval.
[Structured result](atomic_financial_corrections_result.json)
