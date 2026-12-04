# Combined Report And Deadline Qualification Admission

Continuing Q121-16.8 requirement qualification under the owner-approved
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[phase](../../../upgrade/implement.md#q121-16-8) and
[guide16.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
Exact targets: HDA-10 and HDA-12, following the source-only feasibility in the
[capital-risk closure](ACCEPTANCE_RISK_METRIC_CLOSURE_REPORT.md). No new phase,
alpha, ML/sampler, economics study, account engine or data/calibration profile.

## Frozen Finite Roster

| Case | Request and independent expected result |
|---|---|
|H10-baseline |Generic actual-feedback strategy; four cumulative source reports with actual incremental spot/position operations. Primary300lots at10s, hedge-200at16s, late-50at22s during cancel20/effective24, replacement-50at28s. Opening20,000QUOTE, lot/base quantum0.01; each actual operation pays one0.01QUOTE fee. End BASE3, position-3, net exposure0, NAV19,999.96; four original fills/four fee counts; residual integral27BASE-seconds. |
|H10-retry |Same owner-independent request plus one exact logical retry of the cumulative250-lot late report, at the same clocks. Only transport IDs/microstep differ; logical report/revision/cumulative sequence, operation and fee identity stay fixed. No duplicate hedge/fill/fee or rewritten earlier knowledge clock. Same commands/received decisions and financial buffers; raw input/work/timing differences stay retained. |
|H12-deadline |Existing public hedge-shortage recipe: only primary opportunity; modeled initial100QUOTE, primary30,000lots=3BASE at10ns; no hedge liquidity through100ns. Residual3 and270e-9BASE-seconds, primary not rolled back; declared deadline90ns emits actual cancel requests, followed by effective physical cancels. Assert PACKAGE_DEADLINE/stopped/incomplete, node/order targets and actor-known dispositions separately from final physical working/pending quantities. No invented ABANDONED field or successful emergency hedge. |

H12 uses one prospective fixture correction before execution: hedge upper price
band13ticks, ceil(125% of the declared10tick price available at0). The old1000
upper band implies up to300QUOTE hedge IM on a100QUOTE account under the current
SELL-risk envelope and cannot certify the intended deadline path. Keep the old
request/receipt unchanged; this is a named bounded successor, not same-input
parity or a risk-gate relaxation. No actual price, fee, horizon, sizing, margin
predicate or policy changes. Pure preflight must prove the new bound and risk
arithmetic before finance. Do not silently widen a band after seeing outputs.

Use exactly three financial owners maximum, one per case, no retry. Any account
error, capture overflow or unexpected result is retained and stops the queue.
Recovery from saved outputs may fix a cold adapter/oracle without executing an
account again. A new invalidated/incomplete invocation needs a prospective
bounded successor; no automatic optimizer or successful-account rerun.

## Artifact And Source Rights

Use the sealed3d7fce69core wheel and315fd984native wheel, freshly installed into
one outside-checkout target. The current source differs only in three APF
files, which these financial routes must not load. Before finance, verify wheel
RECORD/version/API/ABI/capability/ELF, exact target origins and current source
identity for every loaded production module. Repeat after each call. Any loaded
changed/unmatched module blocks the projected qualification. This is a specific
source-matched financial contract witness, not final current-core/APF artifact
certification; that producer/consumer requirement stays open. No native rebuild.

Pinned public fixture modules may be loaded as test input code without adding
checkout production paths. No private alpha or live credentials. Each case has
its full typed request sealed before execution, expected clocks/units/oracle,
durable debit before the financial call, full original result/native/policy/
metadata/error capture before assertion, then independent cold readback.
Do not reconstruct accounting from requested quantity or accept trigger as fill.

## Gates And Resource Contract

Lane `.maturin/q121-16-8/attempt-002/combined-hedge-01`; immutable opening and
90minute deadline. Main owns request/fixture/execution/installer/custody; at most
two disjoint source delegates may author the independent cold oracle/tests or
review bounds/source applicability. Source commands<=600seconds including
two<=90second delegate budgets and180seconds main preparation. Runtime<=900s,
whole commands/custody<=2,400s; short accounts<=120s each. One financial worker
and numeric thread; source RSS<=512MiB, runtime<=2GiB, available RAM>=512MiB.
Retained<=32MiB, scratch+fresh consumer<=256MiB, launch disk>=5GiB+320MiB,
always>=5GiB. Preserve all prior lane costs and evidence, not silently renewed.

Source/pure/negative/oracle/output-writer/architecture gates first; offline
installation and zero-account handshake second; only then the three accounts.
Output admission is measured full capture on these finite fixtures, not a
universal static-bound claim. Financial JSON<=256KiB/public JSON<=2MiB;
native packet<=256arrays/256KiBheader/4MiB. Save complete excess/error bytes
before stopping; no truncation or audit removal. No network/build/benchmark/
optimizer/CI/release or automatic change to defaults.

Host custody inherits the capital-risk terminal chain. Preserve exact artifacts,
source, requests, all outputs and FAILs; verify protected hashes twice and only
remove the reviewed inactive fresh target/installer scratch after proof. Check
actual free bytes/inodes, not summed hard-link sizes. Do not clean unrelated
cache/environment/data or repeat completed studies. ATM-10 parent-control and
other remaining acceptance/disposition obligations are not granted or waived here.
