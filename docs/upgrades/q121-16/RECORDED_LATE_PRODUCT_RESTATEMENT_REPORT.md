# Native recorded fill restatement after linear futures expiry

An original recorded order partially reduced a linear futures position, and
expiry closed the remaining position at its original fixing. The native owner
then paid the first part of the expiry claim. A later recorded correction to
that pre-expiry fill was refused by the original recorded gross risk route,
even with an explicit modeled restatement event. A correction without that
authority still fails and preserves the original native cash and positions.

The existing native modeled restatement now composes with the recorded order
owner. It commits the amended fill, its outstanding claim and the affected order
hold in one journal. The original expiry posting, amount already paid, original
funding entitlement and funding cash remain in the audited original vintage.
The new claim row changes the outstanding receivable or payable. A subsequent
explicit payment posts cash. The recorded endpoint requires
`order_recorded_gross_linear_product_restatement_v1` together with the existing
modeled restatement capability. A compatible V6 request carries
`authorize_fill_restatement_v3` for the correction operation at its actual
availability clock, and the correction refers back to that authorization.

| Named case | Original total | Paid at 19 | Revised total at 22 | Remaining after revision | Actual cash at 25 | Alpha closed PnL | Two-action net PnL |
|---|---:|---:|---:|---:|---:|---:|---:|
| Receivable remains | 16 | 5 | 8 | +3 | +3 | +69 | −27 |
| Overpayment creates a payable | 10 | 8 | 5 | −3 | −3 | +60 | −36 |

The fill revision changes the original one-lot reduction at 95 to two lots at
96. Account Alpha's position stays flat after expiry. The journal releases the
10-unit hold and records no new physical fill at correction. Settlement and
funding post in native currency. Actual FX executions close currency inventory.
The two completed actions have 12 reporting units of execution fees, 14 units
of funded cost, and 50% win rate. Client receipts close Alpha at 32 and Beta at
33. At 31 the native cash is settled and both outcomes remain open. The inclusive
33–35 report selects Beta at −96 and retains its own lifetime costs. A six-cell
control on each artifact delays only the actual compensation receipt to 34.
Cash stays settled and Beta still closes at 33 while Alpha waits for its own
receipt at 34.

Both independent isolated and pooled cross gross risk profiles pass. Fresh
processes restore the book before the correction, after the claim revision and
after settlement. The final continuation dispatches only the two receipts and
makes no new fills. Cold readback reconciles native position and cash rows and
checkpoint joins without starting an account. These controls cover a recorded
reduce-only order whose corrected fills exhaust its leaves. The explicit
expiry retirement successor covers a corrected order with terminal unfilled
lots. [Expiry retirement qualification](PRODUCT_ORDER_EXPIRY_RETIREMENT_REPORT.md).
General working amendments, mixed products, shared action membership, liquidation and broader
native margin/partial/async/FX/hedge combinations remain OPEN.

The initial local build exceeded its scratch budget. The local successor used
one compiler worker with debug artifacts disabled and completed within budget.
The initial test exposed an omitted Python allowlist entry, which was added and
retested. The initial fresh-process run reached its checkpoint retention budget.
The successor reused seven completed phase books and increased the checkpoint
budget for the remaining stages. Failure logs and original books are retained. CI, release and default
promotion remain untouched.

Source, wheel and rebuilt sdist wheel each pass 168 native integration
and 3,319 strict tests. Rust passes 1,035 library tests with 12 ignored
and 47 product integration tests. The cold reader verifies 48 fresh-process
books, including 12 terminal books. Scratch has been reclaimed.
