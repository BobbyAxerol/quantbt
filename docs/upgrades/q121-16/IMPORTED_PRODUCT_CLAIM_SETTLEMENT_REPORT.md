# Settlement of pending product claims after detached native handoff

The /116 artifact pair refused a V6 detached import when the preceding
owner had already delivered its receipts but still held a corrected
expiry receivable or payable. The current Rust `recorded_orders` route
seeds those closed linear futures claims from the sealed predecessor.
Each imported claim retains its original identity, physical owner,
currency, earliest payment, total, outstanding amount and revision.
The opening receivable and payable buckets must exactly reconcile to the
claims and any existing transfer receivables.

New `ProductEvent` payments name the original claim with
`payload=(claim_id, count)`. The native owner derives the payment side
from the outstanding amount. Only an explicitly admitted payment reduces
it. The native input preflight rejects a single or cumulative overpayment,
including across a multi-event append. The checkpoint validates the
inherited claim roster against actual dispatched payment operations,
with its original terms bound into the root identity.

| Control | Reconciled result |
| --- | --- |
| Opening at 32 after the prior owner delivered all feedback | The first strategy owes 2. The second strategy is owed 6 in the same-side case or owes 6 in the opposite-side case. Opening cash matches the sealed prior native book. |
| After availability 38 and before the two new receipts | The first payable is cleared. The second claim has 2 remaining after the payment of 4. The two payment receipts are still pending. |
| Restored payment and real FX conversion | The successor books the 2, 4 and 2 payments once each. Exactly two new conversion fills run. The actions qualify at receipt clocks 53 and 55. Net PnL is 78 with two long inventories and 62 with physical long/short inventories. Win rate is 1/2 in both cases. |
| Three detached owners | The handoff at 41 rejects the still-pending receipt. At 42 the second handoff carries only the remaining 2 on the original claim. The three-segment result preserves the continuous book's PnL, fees and funding. |
| Changed opening bucket or overpayment | A changed opening receivable fails the original seven-bucket join. A single payable overpayment and a combined receivable overpayment fail root and append admission. An unchanged retry retains the same checkpoint and paid prefix. |

The nine focused controls are part of 78 passing Python tests on source,
the direct wheel and the wheel rebuilt from the sdist. Fresh processes
verify four current checkpoints and one compatible /117 checkpoint. The
current checkpoints retain the original three payment amounts and values
of the new FX conversions. A current core paired with the predecessor
native wheel explicitly refuses this import at both adapter and native
factory boundaries.

The Rust engine, product lifecycle and recorded-order suites pass 1,094
tests, with 12 ignored. Architecture and documentation link gates pass.
Cleanup confirms 11 scratch roots were removed, checks 1,908 retained
hashes twice and confirms both core wheels are byte-identical. Deduplication
adds 2,367,488 bytes of measured free space. Historical custody remains
incomplete.

This is the named closed linear expiry, recorded physical V6 profile.
The same import capability is used by fresh open and restore. Use the
complete original request chain with `with_action_fx_basis` for reporting.
Unreceived prior feedback still requires a full-state checkpoint. Broader
open product positions, correction of a predecessor's fill from the new
owner, other product obligations, account sharing and generalized
execution/outcome remain open. Q121-16.7 and 16.8 remain open. Earlier
Rust boundary evidence remains unavailable. Nautilus remains opt-in for
owned stops. OHLC/OLHC remain declared simulation paths. CI and release
await approval. [Structured result](imported_product_claim_settlement_result.json)

The /119 successor covers handoff of pending product payment receipts and
preserves their original client receive times. [Successor report](IMPORTED_PRODUCT_RECEIPTS_REPORT.md)
