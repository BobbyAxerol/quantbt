# Financial Original-Result Report Ownership: Source Admission

22 November 2026 UTC, baseline `4a0432c`, existing Q121-16.7/R04.
Follow the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[scope lock](COMPLETION_SCOPE_RECONCILIATION.md),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [cleanup](../../BUILD_TEST_CLEANUP.md). No new phase or financial profile.

## Existing Evidence And Exact Gap

The [actual financial metric caller](FINANCIAL_METRIC_NATIVE_REPORT.md) saved
four metric records. The fourth is a report read on the original result after
its task closes; it remains unattributed in the old receipt. Preserve that
receipt and account. This is missing report provenance, not wrong NAV/account
economics. Reactive cold results already have capture-local weak provenance.

Reuse that registry/context mechanism for original `FinancialWfoResultV1`
objects, with a distinct strict financial source validator. Registration must
bind the actual completed native bridge, request and still-active financial
window/task, without calling getters or replaying finance. Later reads restore
only metric context, never reactivate a task/account. Require complete original
bridge/window/task/request custody before attribution; conflicting active tasks,
changed or failed sources must reject. Unregistered, copied, foreign-capture or
unsupported results retain unavailable attribution; do not infer the last account.

The frozen/slotted financial result needs weak-reference support (supported
Python >=3.11). Preserve dataclass fields, pickle/copy values and existing APIs.
Only the existing metadata-only public WFO attachment may transfer provenance
to its replacement wrapper, with exact native/history/score object identity.
Ordinary copy/deepcopy/pickle must not gain original-result rights. Capture and
results must be releasable; no strong account/output registry or new cache.

Metric dispatch and numerical/report contents remain unchanged, as do native
source/artifact, account/order clocks, fees/funding, objectives, sampler and
Ridge. Disabled capture remains default. Existing V1/V2 snapshot layouts and
whole-study qualification flags remain unchanged. This does not supply an
independent required-metric population or recover lost old study provenance.

## Source Gates And Resources

Lane `.maturin/q121-16-7/attempt-001/financial-original-report-source-01`.
Capture genuine preimages before edits. Main owns production/docs/harness;
one disjoint delegated writer owns focused tests and affected test fixtures,
with no test execution until all writers close and the source seal is frozen.
Test original dispatch identity, post-task context, attachment, disabled parity,
all six physical task roles, copy/pickle/weak release, failure/capacity/nesting,
foreign source/request/native owner, failed/incomplete custody and reactive
compatibility. Preserve original failures and invalidate only affected nodes.

One test worker/thread, source RSS <=512 MiB, commands <=180 seconds each /
600 seconds total, all work/custody <=1,800 seconds, wall <=120 minutes from
saved opening. Scratch <=64 MiB, retained <=48 MiB, disk >=5 GiB+128 MiB forecast,
RAM available >=512 MiB. No application native import, account, JIT, optimizer,
fit, build, benchmark, HTTP, CI or release. Pure tests use explicit source
doubles; they are not actual public/account qualification.

After focused and affected financial/reactive regressions, run architecture,
docs/whitespace and exact protected host cleanup with two full hash/owner
passes. Keep all actual packets, failures, source/artifacts, private alphas/data,
environments and offline dependencies. Affected actual public/installed proof
requires a separately registered finite admission after source gates; no old
account or optimizer is rerun here.
