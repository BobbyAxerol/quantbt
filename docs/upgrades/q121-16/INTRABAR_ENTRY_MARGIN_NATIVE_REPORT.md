# Exact Native Entry-Margin Qualification

19 November 2026 UTC; baseline `56dc731`. Status:
**BOUNDED_SOURCE_CORE_AND_EXACT_NATIVE_PUBLIC_ROUTES_PASS /
FULL_P0_P1_P3_AND_FINAL_INSTALLED_PAIR_OPEN**.

Follow the [admission](INTRABAR_ENTRY_MARGIN_NATIVE_ADMISSION.md),
[policy contract](../../contracts/intrabar_entry_margin_v1.md),
[machine index](intrabar_entry_margin_native_result.json) and
[approved correction plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
This supersedes the earlier native-runtime-open state only for the bounded
routes/fixtures below; historical source receipts keep their original scope.

## Actual Native Results

One default-feature native **0.4.4** wheel was built offline and staged with
RECORD/source/origin/product checks. Wheel SHA-256:
`1eae5de0b57fb03ca6782815db19e579cb4bd20c68169aab81ccc055522e427b`.
The extension SHA-256 is
`8f6a1c27038d02d2789afa09f138f057e1b3be6a160c83a2659b87ca24eadd58`.
Previous same-version wheels were not overwritten or relabeled.

| Proof | Result |
|---|---|
| Exact schema/getter preflight | Policy schema 1; corrected/legacy getter and request fingerprints differ. Codes 0/3/255 reject before financial execution. |
| Matched source matrix | **52 Rust public-helper calls PASS**, comparing all dense financial paths, actual fill fields including UTC timestamp, status and caller/effective policy with 104 saved reference/compiled-Numba outputs. No source account rerun. |
| Facade/prepared | **4 endpoint calls PASS**: regular/session x direct/prepared, preserving the same selected policy and financial result. |
| Retention | **3 direct calls PASS**: score/compact/audit-limit-1 on the same three-fill reversal. Financial/metric summaries and terminal fingerprints agree; audit truncation is visible, not called full audit. |
| Request/output ownership | **2 direct calls PASS** on the same immutable request across cache clearing and prior-array mutation; later results remain unchanged. This is fresh per-execution state, not a segmented/reset-session API claim. |
| Cold custody/accounting | **56 complete public objects + 61 complete native outputs PASS**; 56 full-audit accounting reconciliations and five direct retention/ownership controls. No financial replay. |

Total: **61 native executions**, comprising 52 public-helper, four facade and
five direct calls. A public call is not added again as a second native session.
Each actual native input/output is captured before public adaptation/assertions.
Instrumentation forwards the original buffers/kwargs to the real staged native
class; it does not simulate fills or replace financial output.

## Economic Meaning

The native results confirm the independently registered source controls:
10 at 100 with capital 1,000/leverage 1/fee 0.0004 is rejected under
`post_entry_fee_v1`, with no position or fee. Nine is admitted, equity 999.64.
Fee-zero equality still admits. Lot, multiplier, buffer, leverage, slippage,
long/short and regular/session variants match. Reducing exits remain possible
below initial margin; reversal uses funds after the actual exit and exit fee.
The original gap exits preserve 618.632/618.328 before any replacement entry.

Legacy/default controls remain legacy: they can admit the historical boundary
and leave equity 999.6 against IM 1,000. That reproduction is not approval of
the capacity gap. Corrected requests have distinct identity and observable
effective policy; default migration is still an explicit remaining decision.
Sizing is not automatically reduced to make a rejected request affordable.

These are short synthetic execution/accounting controls, not evidence of alpha
profitability, long-horizon economics, venue fidelity or improved Sharpe.

## Source And Failure Custody

The public adapter now validates the policy actually returned by native and
exposes it for corrected requests. Caller metadata cannot stand in for the
executed policy. A post-commit mismatch raises while retaining the complete
original native payload on `quantbt_native_intrabar_output`, with
`quantbt_execution_complete=True`. This indicates that native returned, not
that the mismatched result passed reconciliation; it must not trigger a blind
financial retry. Legacy metadata shape remains unchanged.

**13 current harness source nodes PASS**, plus **9 permanent repository
regressions PASS** in `tests/q12116/test_intrabar_entry_margin_output.py`.
The validator scenarios overlap intentionally; these are not 22 independent
economic experiments. Earlier 11/12-node source receipts remain historical.
The 79 prior Python and 91 Rust library nodes are dependency-revalidated reuse,
not fresh executions in this lane. Architecture PASS; Rust was not rebuilt
after the Python-only custody completion because its source/artifact stayed exact.

Two pre-financial harness failures are retained: revalidation reused an immutable
receipt name; instrumentation requested a nonexistent prepared-market
`fingerprint` getter. Both occurred before any account. The latter was corrected
to actual `bars/symbols/prepared_bytes` plus an explicitly declared source tape
signature, not an invented native content hash. A protocol-specific test and
real zero-account preflight then passed. No financial execution failed/retried,
and no native build was repeated.

## Work, Resources And Limits

Guarded commands, including the failures and source completions, total
**290.858801987 seconds**; build command **208.555423168 seconds**; native control
command **6.896666751 seconds**, including its Python imports/capture/oracles.
Maximum sampled owned RSS **1,156,882,432 bytes**. These are scoped command
measurements, not end-to-end task timing or a matched speedup claim.

Largest observed complete native JSON: **5,400 bytes / 21 arrays / 363 raw array
bytes**. Largest complete public object: **9,908 bytes uncompressed**. Existing
caps were not raised. This demonstrates these fixed fixtures, not universal
output bounds or long-audit capacity. Host cleanup/custody and exact retained
artifact/packet hashes are in the machine index; all failed receipts/costs remain.
Build logs retain existing private-interface/PyO3 warnings, not a warning-free
certificate. No main environment mutation, network, optimizer, CI or release.

The core was loaded from the source checkout with the isolated exact native
wheel. This is **not** final core-wheel/sdist/installed-pair qualification.
Full chronological backend coverage, public multi-TP transport/lifecycle,
P2 venue profiles, P3 closed-campaign reporting/WFO/holdout continuity and
remaining 16.7/16.8 requirements remain open. No default promotion or whole-guide
PASS follows from this bounded native result.
