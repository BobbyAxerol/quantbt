# Quantity corrections on working native spot orders

Use the existing Rust native-currency orders endpoint with audit retention
and explicitly authorized incremental recorded reports. Verify that the
prior provider refuses three corrections after the first original fill.
Keep those partial books, their as-booked fill and the live hold.

| Case | Expected cash, reserve and base before correction | Expected values after correction | Expected closure |
|---|---|---|---|
| Increase the first fill from one to two lots with an original total of four | 596, 303, 1 | 602, 202, 2 | Closing cash 1,017 and net +17 after fees 6 |
| Bust the first fill of a three-lot order and reverse its fee | 697, 202, 1 | 697, 303, 0 | Closing cash 1,005 and net +5 after fees 2 |
| Bust the same fill with cash limited to 303 and retain its fee of one | 0, 202, 1 | Correction refused atomically | Partial book retains one original fill and zero corrections |

The original fill is economic at 5 and received at 11. The correction is
available at 8 and received at 14. The native reserve posts at 8. Restore
one original fill and an exact 1 MiB caller state in a fresh process, then
observe two new physical fills. Read both ledger vintages and verify that
as-booked updates, owned order state, received knowledge and closed action
agree. Use a cold reader that denies native execution on all three targets.

Target source, wheel and a wheel independently rebuilt from the sdist.
Use the measured offline compiler budget of 485 MiB scratch, 145 MiB
retained and 5 GiB free-space reserve. Reference-only runs use 16 MiB scratch
and 64 MiB retained. Remove inactive scratch and verify exact current
archives, installed targets and retained books. Review older core-only
extractions against their archives before retiring them. CI, release, push
and default promotion await approval.
