# Package outcomes from actual native spot conversions

28 November 2026 UTC. [Admission](OWNED_SPOT_CONVERSION_ADMISSION.md).
[General requirements](GENERAL_COMPLETION_REQUIREMENTS.md).

Two sequential packages use the same physical spot account and the same
intermediate currencies. Each acquires 220 intermediate units at 1. Each
then acquires two asset units at 100 in the intermediate currency. The
native asset exits are 110 and 90. The packages convert their respective
240 and 200 residual units back to reporting cash at 1.2 and 0.9. The
diagnostic FX rate is deliberately set to 1.7 for the intermediate currency.

The original journal returns 2,020 reporting units on an opening 2,000.
Package 91 has gross +68, fee 4 and net +64. Package 92 has gross −40, fee
4 and net −44. `FinancialActionPlanV5` matches each native cash and fee
posting to the original package and exact order. It applies the native
currency's declared decimal quantum and rounding to verify the quote
side. Only actual conversion cash enters the reporting net.

| Horizon | Original orders and receipt boundary | Report |
|---|---|---|
| 26 | Seven fills. Package 91's conversion filled at 24. Package 92 still holds 200 intermediate units. | No closed action yet. |
| 27 | Package 91 receives its final report. The other package's foreign balance remains. | Package 91 closes at +64. Fee 4, win rate 100%. |
| 29 | The eighth fill converted package 92's remaining foreign cash at 28. | Package 92 remains open until its own receipt. |
| 31 | Package 92 receives its terminal report. | Net +64 and −44, fee 8 in total, win rate 50%. |

The native shared buying-power control executes eight real fills and ends
with 2,060. Its second package spends 200 intermediate units before its
own acquisition. The package action report is unavailable for this
lifetime. The original account book remains available. The query still
enforces actual package ownership when pooled physical reserves allow
the order.

The fresh source and installed restores across 29 to 31 each retain the
full 1 MiB caller state and eight inherited fills. The final receipt
creates zero physical fills. A foreign-currency fee guard stops the
endpoint before any owner is started. Four retained direct spot outcome
records remain byte-equivalent when decoded and rendered with this core.

This scope uses original fixed client sequential spot packages, rooted
in reporting cash with fees in that currency. Foreign fees, corrected or
imported owner cash, general dynamic order reentry, funding, margin and
hedge remain OPEN.

The scoped software tests and local scratch cleanup are complete.

Source, wheel and the wheel rebuilt from sdist each passed 3,319 strict
regression nodes and 12 native direct-spot compatibility cases. Cold
readback re-adapted 24 actual FX package books with 161 physical fills
and 24 inherited fill observations, plus four prior direct spot outcomes.
The cold runner started zero financial owners.

## Terminal custody and scratch cleanup

The terminal check removed 37,291,856 logical bytes in
3,506 inactive scratch files. It also retired
2 superseded core-only extractions,
covering 16,922,820 logical bytes in
1,522 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by 79,859,712 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 507,213 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `shared-package-conversion-51/exit-custody.json` links the receipt.
