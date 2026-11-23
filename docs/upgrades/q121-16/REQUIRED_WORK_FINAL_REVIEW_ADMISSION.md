# Required Work Final Source Review

The two disjoint original audits are closed. Before publishing the new current
source/cold certificate, one independent reviewer checks the exact new
`source_join.py`, `financial_join.py`, `portfolio_join.py` and their focused
tests in this lane against saved original inputs and the completed current
outputs. In particular check identity partitions, empty-attribution exception,
native/logical failure distinction, projection limits and unsupported population
claims. No production/source edits, SDK/native/JIT/account/test/build execution.

Sole output `reviews/certificate-review.json`; <=8 MiB reads/30s commands,
RSS512MiB, finish14:40UTC. Add30s conservative source booking (390s total,
not measured runtime), still source600s/whole1,200s and original15:24:34UTC
hard stop. All other budgets unchanged. Main retains previous FAILs and cannot
replace an unresolved finding with a generic review PASS.
