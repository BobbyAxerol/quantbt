# Pre-Task Rejection Ledger: Source Qualification

23 November 2026 UTC. Q121-16.7 Task A/R04; source-only correction of the
specific telemetry issue exposed by the completed mature cost pair.
[Admission](GENERATION_REJECTION_LEDGER_SOURCE_ADMISSION.md),
[fixture successor](GENERATION_REJECTION_LEDGER_FIXTURE_SUCCESSOR.md),
[wiring successor](GENERATION_REJECTION_LEDGER_WIRING_SUCCESSOR.md),
[structured result](generation_rejection_ledger_source_result.json).

## What Changed

Only the detached legacy-work reducer changes in the package: a FAILED strategy
dispatch with the exact built-in `NonPositiveExecutionPrice` exception may have
no scoring consumer. Its actual dispatch is still counted, its FAILED outcome,
exception and empty consumer roster remain, and no account, task, native zero
or successful strategy is synthesized. Unknown errors, unconsumed COMPLETE/
PARTIAL/CANCELLED dispatches and unbound/duplicate native bridges retain their
existing fail-closed behavior. Financial pruning, fills, accounting, scorers,
Ridge, sampler, public endpoint/config/schema and Rust are unchanged.

An original-source positive test reproduced the consumer-missing failure
before the patch. Its red XML/log/receipt remains `EXPECTED_RED_NOT_PASS`.
The source change then passes that case and the surrounding failure/ownership/
native-row/alias/overflow/source-plan/expected-population contracts.

## Current Test Evidence

781 unique current source nodes are qualified, not 781 new executions:

- 139 unchanged PASS nodes reused from the first run.
- 636 unchanged PASS nodes reused from the broad successor.
- Six financial-wiring nodes recertified after their namespace repair.

The first run retains 142 PASS / three invalid-fixture FAILs. CapturedSpan
correctly rejected contradictory outcome/exception combinations before the
reducer; six changed cases were invalidated and retested at the proper ingress.
The broad successor retains 639 PASS / three old wiring-fixture FAILs. That
method-level harness omitted the existing shared measurement helper and later
registration name. The correction extracts the actual helper and uses a checked
literal registration double; it does not execute an account, change the NAV
estimator or weaken measurement/phase/capture-disabled assertions. All six
nodes using that namespace were recertified, not only the three failing nodes.
AST checks constrain valid reuse to unchanged functions. Architecture passes.

The saved original fourteen-plus-fourteen source-rejection mappings match the
exact exception class used by this predicate. Their original archive/source
identities and one-to-one joins are retained. This source grant does not reduce
the full saved studies with the new module or overwrite their original ledgers.

## Important Boundaries

A detached exception name is not class authentication. Producer/source
attestation remains a separate requirement. A native bridge may legitimately
inherit an already aligned task inside a nested failed generation; native
work remains counted, but these facts do not establish source-span ancestry
or prove that no native work occurred inside that generation. An explicit
nested counterexample retains those facts and the original qualification
limits. The reducer does not certify financial validity, physical clocks,
successful strategy execution or an entire WFO study by itself.

The independently qualified public P-TA source/archive joins establish the
specific built-in pre-scoring rejection path for the two completed studies.
No general claim about arbitrary user strategy implementations follows from
these 28 witnesses. No accounting, optimizer, forward or causal experiment is
repeated to manufacture a current telemetry receipt.

## Artifacts And Next Gate

One of 640 package source files changed; 639 other package sources and all
463 Rust inputs remain unchanged. The native `d8f8c07a` artifact is reusable.
The previous core wheel remains a valid historical artifact but does not
contain this correction. New core wheel/sdist, exact installed reducer/origin
qualification and complete saved-study reductions are still required under a
separate finite admission. No build, staging, native import, financial account,
optimizer, model fit, network, CI or release occurred in this source grant.

The original off FAIL, active PASS and both raw six-counter UNAVAILABLE/null
ledgers remain byte-identical. R04/R05, final 310-record/96-work-package
applicability and Q121-16.7/16.8 remain open. Q121-16.6 is not reopened.

Final source/privacy/docs checks and host custody are indexed by the structured
result: genuine pre-edit source/test/document archives, two full inherited hash
reads, owner inspection and exact inactive test-scratch cleanup. The owner plan
hunk and all evidence/artifacts/data/current environment remain preserved.
