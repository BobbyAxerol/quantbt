# Accepted limit prices and reduce-only inventory in native recorded orders

The incumbent recorded-order matcher accepted both sides of a limit price
violation. It recorded a sell at 104 for a sell limit of 105 and a buy at 96
for a buy limit of 95. A separate late recorded report also created an
opposite position after another order had already closed the original
inventory. The old behavior reproduced on isolated and pooled cross margin
in the retained original books.

The native journal now enforces the price of the accepted revision cited by
an actual nonzero execution or correction. Prices at the limit and actual
price improvement remain eligible. An amendment can change the current
working order terms while a late report remains bound to the earlier revision.
The native owner also requires current owned inventory for original
position-reducing executions at commit. It rejects a zero balance, a
same-direction fill or quantity beyond the actual reducible lots before the
financial posting and order history update. A conflicting report stops the
run at the native boundary and exposes the original partial ledger.

| Original event | Independent account outcome |
| --- | --- |
| Sell limit 105, source price 104 | Refused before the fill and fee post |
| Buy limit 95, source price 96 | Refused before the fill and fee post |
| Economically prior fill with one lot still present | Accept the full lot at the original 106 sell or 94 buy, with economic time 10, availability 15 and receipt 34 |
| The same delayed fill after an independent exit is committed | Refused, both positions remain flat, cash 114 and 92, fees 6 |

A revised price of 89 against the original sell limit 90 is refused with
its earlier fill intact. Exact native package compatibility now requires
`order_recorded_limit_and_reduce_integrity_v1` at runtime for recorded
order profiles and reports. The previous wheel is refused before its first
owner. The original request serialization remains available for audit.

The new Rust suite passes 1,035 tests with 12 ignored. The maintained
integration suite passes 109 tests each on source, installed wheel and wheel
rebuilt from sdist. The three strict suites each pass 3,319 tests. Cold
readback compares 48 candidate and 16 original native books, including 24
stopped candidate ledgers, without executing a financial owner. Offline build
and test scratch is reclaimed at exit.

Eight fresh restores start from native checkpoints saved before the delayed
report, covering both signed positions and both margin laws. Four receipts
close the remaining lot on the original clocks. Four conflicting receipts stop
with the restored account operations, positions and charges intact. Cold
readback checks 16 root and continuation books without replaying fills.

The named proof covers original position reports, exact limit comparison and
price corrections at the accepted revision, including late reports after a
cancel or amendment. General historical conflict reconciliation, arbitrary
inventory corrections across owners, older checkpoint provenance, native
margin/hedge settlement and broader package or venue execution remain OPEN.
CI and release await approval.

Scoped local scratch removal and the exact artifact checks passed.
