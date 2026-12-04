# Cash at an inclusive native outcome report boundary

The native outcome history includes closes at the report's start timestamp.
When that start coincided with an imported owner's opening, the report
previously took cash from the successor, which already included the
predecessor's postings at that timestamp. The report now takes cash
strictly before the start. The successor's actual opening cash remains
visible alongside the report baseline.

| Control | Verified accounting |
| --- | --- |
| Native prefix close with a 10-unit gain exactly at import | The predecessor ends and the successor opens at 1,010. A report starting at import uses 1,000 and includes the close. |
| Native interval starting after import | The baseline is 1,010. The report has one close and −10 PnL. |
| Zero default pre-start cash | The default report is unavailable. Explicit intervals with observed positive cash still report with their own baselines. |
| Authored funded history with a 0.17 charge exactly at import | The report starting at import uses 999.97. An interval starting later uses 999.80. The closed episode retains 19.75 lifetime net PnL. |

Five of eight targeted controls reproduced the error on the exact
predecessor core. The source, direct wheel and sdist-derived wheel each
passed 271 controls, with the same native wheel. The close and carry-in
tests ran through the public audited fill replay. The funded example
used independent authored audit rows. The architecture and cleanup
checks passed.

The change applies to the admitted single-account, single-currency
outcome histories and their funded, corrected or order-backed variants
where those histories are already supported. It uses the existing cash
postings and leaves the inclusive outcome selection in place.
General outcome authority, durable restore and native margin, arbitrary
partial/async, FX and hedge remain open. Q121-16.7 and 16.8 remain open.
CI and release await approval.
[Structured result](outcome_scope_cash_boundary_result.json)
