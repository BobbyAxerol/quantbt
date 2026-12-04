# Native imported V6 foreign debt and causal FX

The original native owner recorded 20 units of foreign principal and four
units of interest, later settled the actual debt, and finished with 411 quote
units for Alpha and 201 for Beta under both margin laws. The old V6 report
refused the action history because principal and interest used a different
currency from reporting.

The V6 readback now retains native postings by account and currency. Native
principal is neutral in realized PnL. It values accrued interest at the last
quote known at the accrual and paid interest at the last quote known at payment.
Here four foreign units are valued at eight reporting units at accrual and four
at payment. Alpha's realized result already includes the four-unit cash debit
once. The scope baseline values the net native holding in each currency before
reporting rounding. A later valid FX quote cannot reprice a stale earlier cost.

| Outcome | Full lifetime | Close scope 34–38 |
|---|---:|---:|
| Authoritative closes | 2 | 1 |
| Closed PnL | +12 | +111 |
| Execution fees | 12 | 5 |
| Win rate | 50% | 100% |

Beta closes at receipt 33 for −99. Alpha closes at the payment receipt at 36 for
+111. The signed currency balances give a scope-23 available value of 890 and an
outstanding debt value of 72, for net 818. An FX rounding control verifies the
combined holding independently. The test exercises isolated and pooled cross
gross margin in separate owners. Across cold readback of four original and six
restored native books, the terminal process appends no new fills or inherited
financial operations.

General outcome, durable restore and native margin, partial liquidity, async,
FX and hedge composition remain OPEN. This proof covers the named audited
recorded imported V6 route. CI, release and default promotion remain untouched.

Source, wheel and rebuilt sdist wheel each pass 156 native integration
and 3,319 strict tests. The same native build retains 1,035 Rust test
passes. Each artifact passes both margin laws through three distinct
processes. Local build and test scratch was reclaimed.
