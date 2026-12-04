# Atomic recorded correction of dependent product claims

The preceding native pair rejected a batch of historical fills at the
first product authorization under both isolated and pooled cross. The
two original claims of 5 and their previous payments remained intact.
The same batch without authority also failed at its recorded correction
event.

The native recorded correction batch now accepts the existing
`authorize_fill_restatement_v3` event for each dependent correction.
Each member names its own authorization as its source cause. The
committed operations share the actual batch cause, and the native
product trace retains the preceding authorization for each root. The
financial preview restates all affected position keys together, reprices
the dependent claims from their original fixing and commits one journal.
The last authorized member for a position anchors its claim tail. Prior
payments and observed funding retain their own economic and receipt clocks.

| Native control | Expected and observed outcome |
| --- | --- |
| First owner expands its original reduction from one to two lots | The original total 5 becomes 0. Its earlier payment of 2 remains, so its balance becomes a payable of 2. |
| Second owner voids its original reduction | The original total 5 becomes 10. Its earlier payment of 4 remains, leaving a receivable of 6. |
| Atomic correction at 20 | Available balances move from 108 and 94 to 126 and 102 through fill restatement. The claim revisions reclassify outstanding amounts without moving cash. Both expired orders retain zero working lots. |
| Funding entitlement and cash | Each original observation used one lot and paid −2 native counts. The revised fill history preserves both observed entitlements and funding cash. |
| Actual compensation and receipts | Available ends at 124 and 108. One action closes after receipt at 31 and both close at 32. Their total net PnL is 32 with 4 fees, 4 funding cost and 100% win rate. |
| Missing authority, wrong authority, stale frontier or receipt capacity | Both original claims, positions and cash remain. Neither correction root nor claim tail commits. |

Use `order_recorded_product_claim_correction_batch_v1` for a recorded
batch containing an explicitly authorized product restatement. Use the
same existing authorization input and original `recorded_reports`
batch shape. An authorization for an unrelated single correction does
not add this requirement to an ordinary recorded batch.

The first fixture run had four assertion failures. Three failure paths
now compare the native pending claims of the rejected transaction. The
capacity fixture now exhausts the order receipt capacity at commit
preflight. The initial fixtures and results are retained alongside the
final results.

The 15 focused controls pass. The selected regression roster passes all
529 tests on current source, on the direct wheel and on the wheel built
from the sdist. Both core wheels have the same SHA-256. Three separate
processes verify checkpoint capture, restore and compatibility with the
predecessor native wheel. Four current checkpoints preserve four inherited
fills each and add zero physical fills while delivering two correction
receipts and the later payments. A fifth checkpoint from /115 restores
and executes its two expected suffix fills. The predecessor native wheel
refuses the new input at the typed, component and live append boundaries.

The Rust engine, product lifecycle and recorded-order suites pass 1,094
tests in total, with 12 ignored. The architecture gate passes. Cleanup
checks 13 removed scratch roots and verifies 1,452 retained hashes both
before and after deduplicating the identical wheels. The measured free
space increases by 2,367,488 bytes. Historical custody remains incomplete.

The named controls cover recorded linear futures claims on distinct
physical accounts. General cross-product, shared package and imported
ownership, broader outcome/restore and native margin/partial/async/FX/hedge
remain open. Q121-16.7 and 16.8 remain open. Older Rust boundary evidence
remains unavailable. Nautilus remains opt-in for owned stops. OHLC/OLHC
remain declared simulation paths. CI and release await approval.
[Structured result](product_claim_correction_batch_result.json)
