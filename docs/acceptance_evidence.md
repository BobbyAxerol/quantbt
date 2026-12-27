# Reusing QuantBT acceptance evidence

Start each upgrade with the last reviewed evidence for the same behavior.
Keep the original result immutable. Record a new decision for the candidate
in the [unified plan](../upgrade/implement.md) or a linked phase report.
Do this before scheduling expensive work and check it again after integration.

## Decide per claim

A claim identifies the public route, resolved backend, profile, economic
rule, scenario and observable outcome. For example, a test that a margin
observer reports a shortfall at a bar close cannot certify order rejection
at admission or intrabar liquidation. Track each separately.

1. Pin the original accepted commit and tree, owner, receipt location and
   SHA-256 from the reviewed record. Resolve to the original run even across
   several releases. Verify its recorded inputs and retained outputs before
   reuse. A missing file, hash mismatch, superseded oracle or contradictory
   counterexample reopens the affected claim. Preserve both records.
2. Pin the target commit, tree and actual build inputs. Compare them with
   the original, including changes on merged branches. Account for generated
   code, dynamic imports, configuration and shared dependencies. Record which
   files, symbols and contracts can influence this claim, who reviewed the
   comparison and why each difference is irrelevant or requires a rerun.
   If the boundary is uncertain, rerun the enclosing suite.
3. Compare the expected roster with the actual full node IDs, parameters,
   runner, interpreter, backend and installation role. Check fixtures,
   independent oracle, tolerances, seeds, data manifest, clock policy,
   environment, dependency versions and relevant build flags. Verify that the
   test process actually loaded the claimed package and ELF. A launcher
   preflight alone cannot establish what pytest imported.
4. Inspect the original exit code, JUnit, trace and first divergence. Reject
   missing, duplicate, skipped, deselected, xfailed, collection-error or
   unexecuted cases as proof of success. Preserve exclusions and their
   reasons. A failed shard requires its own recovery. Matching failure IDs
   can hide a changed cause. A mutation counts only when it was applied,
   the intended assertion caught it and the restored baseline passed.
5. Recheck after the last merge or edit. Close only the rows whose decision
   is supported. Keep new and carried results in separate totals, count
   each claim once, and list uncovered rows, owner and next action.

| Decision | Use in the candidate report |
|---|---|
| PASS | Executed successfully on the named target with its declared inputs. |
| INHERITED | A verified prior PASS covers this exact claim. Cite the original run and the impact review. Do not rerun it solely because the branch, SHA or version changed. |
| RERUN | An input or relevant behavior changed, the proof is incomplete or the gate requires a fresh run. Include affected callers and a discriminating negative control. |
| OPEN | Unresolved failure, unsupported scope, missing evidence or pending decision. State the user impact. |

Use these labels for the review table alongside existing receipt formats.
Never edit an old receipt, silently change a pin, relax a threshold or remove
a failing case to obtain a pass. A later fix gets its own trace and result.
A test that confirms a documented refusal certifies only the refusal.

## Select the smallest sufficient rerun

| Change | Keep when verified | Check again |
|---|---|---|
| Documentation only | Unchanged economic tests and build receipts with identical inputs | Links, published claims, examples, inventories and affected package contents |
| Python fee, sizing or clock logic | Unchanged Rust-only results and eligible native wheel | Affected direct and prepared routes, fee postings, NAV, reports, shared consumers and installed package behavior |
| Shared matcher, margin, funding, account or checkpoint | Independent contracts outside the changed dependency set | All affected profiles and callers, boundaries, interleavings, restore, compatibility and rollback |
| Oracle, test harness, fixture, market generation or venue rule | Independent rows with unchanged inputs | Changed node set and consumers, cutoff and negative controls, effective profile dates |
| Compiler, platform, lock, ABI, wheel or ELF | Independent source-level claims with a reviewed boundary | Affected builds, import origins, installation roles and compatibility matrix |

For shared execution changes follow the [execution plan](architecture/execution-plan.md)
through matching, posting, reporting and research consumers. Include route
defaults and fallback selection. Check data actually available at the decision
clock. Reuse a performance result only for the measured workload, hardware,
resource budget and retained outputs. A simulation result gives no independent
paper or live evidence.

## Installation and release boundaries

Use the [artifact reuse runbook](BUILD_TEST_CLEANUP.md) and
[Q121 verification helpers](../tools/q121_runtime/artifact_regression.py).
Validate the producer manifests and retained hashes. For an eligible
byte-identical pair, follow the runbook's verified join, independent rebuilt
installation smoke and original regression. Label the joined coverage
INHERITED. If the join fails, run the affected installation gate. Never
substitute a source import for an installed result, an offline environment
for a locked environment, or a matching ELF for a matching Python package.

Keep each required fresh candidate, hosted CI, approval, holdout and release
gate. Only the gate's explicit reuse rule can substitute prior evidence.
Retain sealed receipts, machine-readable inputs, artifacts and failure logs
through cleanup. If an ignored local path is unavailable on another host,
retrieve the exact approved evidence and verify it or rerun the affected
check. Never put credentials, private market data or account traces in Git.

## Review record

Use one row per claim or homogeneous group with a complete case manifest.
Link a retained manifest for long values. Include full hashes in that manifest.

| Claim, route, profile and owner | Original SHA/tree, receipt and digest | Target SHA/tree and impact review | Inputs, artifact roles, roster and outcomes | Decision, reviewer, evidence and remaining action |
|---|---|---|---|---|
| Example only, native margin arithmetic | Original Rust run and verified receipt | Documentation-only edit, Rust tree and build inputs verified identical | Same workspace tests, toolchain, features and target | INHERITED for arithmetic only. Check the changed documentation separately. |

An upgrade is ready for review when every required row has a disposition
and every unresolved requirement is visible. An OPEN row cannot satisfy
a mandatory gate.
