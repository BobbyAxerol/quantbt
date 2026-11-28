# Observed FX costs for ordinary native spot orders /45

Use the existing Rust orders endpoint in audit mode and an explicit V2
physical-owner action plan. Two accounts start with 1,000 reporting units
and 250 foreign quote units each. Both buy two lots in two partial fills,
sell their two lots and convert the remaining foreign cash through an
actual spot sale. Capture original ledgers before evaluating the prior
observed FX failure. Keep native matcher/ledger, report, and actual event
clock provenance for each root.

The ordinary modeled endpoint closes at +31.60 and −47.60. The paired
recorded version later corrects one sell fee from 2.20 to 2.40 foreign
units without changing its quantity or price. The dispatch of the
original fill at 20 owns its rate of 2.5. A later quote of 4 at 24
cannot change that basis. The recorded result must close at +31.20
and −47.60, with net −16.40, fee 18.50 and win rate 50%. A separate
past-quote expiry control must withhold FX metrics despite an observed
later quote and unchanged physical fills.

Use a fresh `recorded_reports` stream process at each target. The first
owner checkpoints at 24, with six fills, unresolved feedback, and foreign
cash of 265.80 and 226.20. Restore returns the exact 1 MiB caller, and the
new generation adds the real fee correction and two new conversion fills.
Use the full original request chain for reporting. Compare old original
package results cold to preserve their previous authority.

Reuse the exact tested Rust artifact from /42 with one local offline wheel
and sdist core build. One worker with 256 MiB each for retained scope and
reproducible scratch and a 5 GiB free-space floor plus the remaining
budget. Cleanup may also remove the six ignored, inactive core-only
wheel extractions from /41, /42 and /43 after exact file, archive and
host-owner checks. Native provider, source, exact archives, original
returns/checkpoints, ordinary dependencies and current installations
remain available. CI, release and default promotion await approval.
