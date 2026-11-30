# Signed PnL and cost aggregation in outcome reporting

The closed-outcome report could lose a small profit when it summed large
positive and negative PnL. In a native audited fill replay, three position
episodes realized +1,000,000,000, +0.01 and −1,000,000,000. Native available
cash rose from 1,600 to 1,601 cents. The old report returned
`0.009999990463256836`. The corrected report returns `0.01` for the full
lifetime and for the interval starting after the first entry and including
all three closes. It reconciles the selected legs and population PnL to the
same amount, with two wins out of three.

The shared Python/Numba ledger now sums the recorded net and signed costs
using compensated summation. It uses an exact sum of the represented inputs
when the intermediate float sum overflows. For a closed action, the same
sum also includes the recorded shared adjustment before applying the
breakeven threshold. This preserves a winning action where a rounded
subtotal had produced a breakeven. The open-action realized amount includes
the adjustments in the sum across all recorded legs.

Amounts exposed by Reporting V1 remain floats. The existing invalid metric
status applies when the final amount exceeds that range, and the recorded
population count is preserved. This repair operates downstream of the
native account and leaves fill prices, fees charged, and native cash
postings under their existing authority.

| Qualification | Result |
| --- | --- |
| Exact predecessor core with the same native wheel | 14 failures reproduce the regressions, including 2 public audited replay reports |
| Current source | 414 selected tests passed |
| Current direct wheel and wheel rebuilt from sdist | 414 selected tests passed per artifact |
| Broader reporting sweep | 1,290 passed and 101 historical source guards failed on files byte-identical to the predecessor |
| Architecture and artifact custody | PASS. Scratch empty. Identical wheel bytes linked under both verified paths. |

The installed controls include Python and Numba outcome reductions,
native replay and scoped carry-in, retained action and funded reporting,
intrabar outcomes and imported FX. The broader suite and Q121-16.7/16.8
remain open. General imported authority, restore, native margin, arbitrary
partial liquidity, async settlement, FX and hedge remain open. No CI or
release was run.
[Structured result](signed_outcome_accounting_result.json)
