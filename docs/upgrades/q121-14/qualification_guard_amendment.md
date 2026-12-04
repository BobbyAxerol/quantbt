# Q121-14 Post-Run Reporting Consumer Admission

The first final-functional receipt is retained with1failure,1,191passes and
31historical source-lock deselections. The failure is the old MET rule that
forbids a newly added production consumer of `report_contracts`.

Q121-14's approved plan explicitly reuses canonical MET reducers for APF
post-run paths rather than inventing financial metrics. Its
`src/quantbt/diagnostics/apf/research_metrics.py` imports the existing
`ReportingContractV1` and `ReportingCoverageV1` to construct those observations.
It is a read-only research reducer, not an execution or optimizer hot consumer.

The repair adds exactly this one path to the existing consumer guard. It does
not change the shared protected-source admission set, relax the schema's
standard-library-only import test, alter a metric formula or hide another
consumer. All31historical byte-lock non-PASS cases remain separately reported.

The final receipt uses a new `final-functional-v2` directory, so the failed
JUnit/log/source pins are not overwritten. The two newly added bookkeeping
tools are updated only for receipt naming and explicit pin reconciliation.

Earlier controls/benchmarks are reusable because every production, fixture,
financial/scientific and used-harness input is identical. The closeout verifier
checks old hashes and the exact one-line MET guard difference; it records the
two bookkeeping revisions separately. Unknown pin changes still fail. This
is source compatibility with an explicit test-admission amendment, not a claim
that all producer full-source hashes are identical.

Before-amendment full source pins:
`78b6f376f2694bc5d8cc28e030adcef43cba83cb5a40afce068ccbeaf0afc58d`.
The final source hash and final-functional result are recorded in the
[qualification receipt](local_qualification.json) after execution and cleanup.
