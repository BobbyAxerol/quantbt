# Bounded Installed APF And Financial WFO Consumers

Prepared under Q121-16.8 Task B/C. **Not executed by the source-only lane.**

## Purpose And Inputs

Close Q121-13-W05 and the two exact remaining consumer compositions in
Q121-16-W03. Do not repeat a financial study or build a server.
Use the exact retained core 1.2.1 wheel SHA256
`8eeb1d3f63f2ed459fafda2a2a987d8b0fa7527319073f988b706079929be780`
and native 0.4.4 wheel SHA256
`d8f8c07a5393602cd45a7e644aedc67264738b176b8a3b129ae9ce0c6416d50c`.
No rebuild or primary-environment installation is required.

The new public example `examples/apf_consumers.py`, public test
`tests/apf_q12113/test_consumer_wrappers.py` and immutable
`tests/apf_q12113/data/consumer_wrappers_v1.json` are copied as consumer inputs,
not installed as replacement SDK modules. Package/native origins must resolve
to fresh exact-artifact staging outside the checkout, with RECORD/member/hash
and capability checks before numerical calls. No source-package path injection
or site-packages edits are allowed.

## Finite Execution

Three explicit synthetic cases: deposit50 with physical growth65% but net TWR10%,
flow-free growth10%, and crossing from100 to-50 with return-150% and unavailable
log/CAGR. Per case, execute the canonical service, notebook wrapper, folder-backed
application wrapper and actual CLI `main` path on identical semantic input/run
order/plan. Total **12 APF analyses, zero financial accounts/proposals/fits**.
Bundle construction, evidence export, serialization and bootstrap calls are
reported separately rather than mislabeled financial invocations.

The second composition is exactly two financial accounts: the existing
`native_exit_result(missing=None, partial=False, constant_risk=False,
observed_risk=True)` fixture on score and audit. Keep its original six-day
constant100 facts, parameters, 20,000 opening QUOTE, 2,000 entry budget,
fee0.0004, eight-hour risk age and committed-price observations. Expect four
actual fills per account, final NAV19,997.0012QUOTE, flat derivative/BASE0,
matching native wallets/positions and daily score arrays. Reuse the original
independent carry oracle on the audit packet; do not substitute terminal NAV
for daily wallet, fee, funding, position and availability checks. No optimizer,
model fit, new feed or full-WFO replay is requested.

Compare complete canonical dictionaries and identities before presentation,
public redacted outputs separately, exact immutable input retention, statuses,
flow treatment and independent amount/return oracles. APF ratio tolerances
remain explicit (`rel=0`, `abs=1e-12`); carry keeps exact native counts and its
original `rel=0`, `abs=1e-8` monetary oracle. No field or audit dropping. Save complete
case output before assertions and retain any failure/exception.

This is actual installed numerical-wrapper execution, not HTTP/server/DB or
venue qualification. The new test exercises CLI parsing/main in-process; existing
applicable clean-process CLI proof retains its separate provenance.

## Admission And Limits

Before launch, seal source inputs, exact artifacts, fixture identity, ownership,
output/custody harness and zero-account origin/capability preflight. Reuse current
source guards only when their exact selected definitions are unchanged. Do not
reinterpret authored-but-unrun tests as PASS.

Proposed finite cap: one worker/thread, 20 minutes wall, 180 seconds commands
including staging/preflight/tests; custody<=300 seconds and combined<=480 seconds;
<=60 seconds per command, RSS<=2 GiB,
scratch<=128 MiB, retained<=16 MiB, disk reserve>=5 GiB+144 MiB, RAM available
>=512 MiB. Canonical JSON cap remains2 MiB per complete result, estimated from
the three tiny declared inputs and checked against full actual output; no claim
that this estimate is a proven general static bound. The two native packets retain
the existing caps of256 arrays/256 KiB header/4 MiB raw buffers and256 KiB financial
JSON; no bound increase is authorized. No retry, extra account, optimizer/fit,
build, network, CI/release, default or financial-contract change.

Runtime requires its own activation/parent custody seal after source preparation
and admission gates PASS; this proposal does not reset the source-lane deadline
or any older native budget. Exact inactive staging/cache roots must be inventoried
before use, removed only after host-owner checks, and all source/artifact/output
hashes reconciled under the inherited protected custody protocol.
