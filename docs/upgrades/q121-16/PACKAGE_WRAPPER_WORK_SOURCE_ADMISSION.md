# Package Wrappers - Shared Actual Work Source Admission

18November2026UTC, baseline1d0d015, under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md).
Read [Q121-16.7](../../../upgrade/implement.md#q121-16-7), guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).
Q121-16.6 stays scoped-complete;16.7/16.8remain open. Previous turn PROGRESS:
current mixed prepared owner qualified and cleaned with every prior FAIL retained.

## Concrete Gap And Required End State

All five v1 portfolio/package wrappers currently execute directly without the
shared opt-in legacy bridge. Their v2 aliases inherit that gap. Four requests
already have native work authority; `NativePackageScenarioBatchCore` does not.
Do not fabricate scenario accounts from returned score rows, requested tape,
`native_entry_calls` or the scenario count.

Keep each public call/default/financial output unchanged. Use the existing
capture owner and one original execution crossing. No new endpoint, engine,
ledger, prepared cache or alternate financial loop. Default-off calls retain
the exact dictionary execution route. Capture-on uses that same route with an
optional native capsule, and output adaptation remains inside the capture
scope so a post-commit error preserves its original financial owner/prefix.

## Versioned Scenario Observation Contract

The existing scenario batch retains independent immutable request fingerprints
in original scenario order; repeated identical requests are legal, distinguished
by input ordinal and scenario ID0..N-1. Add an explicit scenario-work capability
marker and read-only fingerprint/size surface. A wheel without it remains
compatible for capture-off execution; capture-on records UNAVAILABLE with a
specific reason and never claims measured work or silently retries finance.

Native scenario observation wraps the existing serial reusable-runner score
loop, not a second loop. After each original request, publish its original
probe plus success/error/unwind and parent receive frontier through the current
capsule. Account starts, bars, commands and commit-only fills come from that
request's existing common-session probe. Unentered suffix stays unknown after
error/panic, not queued-cancel or measured zero. One Python crossing may contain
multiple accounts. Output ordinal mapping follows actual successful adaptation,
not requested count. Preserve original exception and failed prefix before
propagation. Capsule reuse/capacity/identity failures happen before finance.

Python declares a distinct scenario bridge identity; it must not pretend these
are runtime-bound prepared candidate/fold bindings. Strictly join full native
scenario IDs/fingerprints/output order. Shared bridge lifecycle and work parser
remain authoritative; missing sources and mixed units stay unavailable.

## Work, Tests And Invalidation

1. Archive exact source/plan preimages, close disjoint Rust/Python writers, seal
   current dependencies and expected pure roster before execution.
2. Rust source tests: off/on full financial bit parity, two distinct and duplicate
   request scenarios, reset independence, output-order identity, original failed
   prefix/unentered suffix, capsule reuse/capacity and detached snapshot ownership.
3. Python pure/fake tests: all five v1 and five v2 delegation branches, default
   exact route/kwargs, one call only, scenario schema/marker/roster/negative and
   getter failures, original error precedence/custody, complete output adaptation
   and shared scope lifecycle. Existing bridge/parser/ledger suites remain gates.
4. Architecture and docs links at unchanged thresholds. No native import,
   compilation, build, account, optimizer, real-data read or timing claim in
   this source lane. Rust tests are authored here, execution is separate.
5. Host cleanup/protected hash chain; current report/index/plan and local commit.

Affected wrapper/capture and scenario-native source certificates become historical;
final native artifact/current public RC06 controls and scoped persistent-cache
resource proof remain mandatory. Existing completed studies are not rerun:
financial rules/defaults/optimizer/model contracts are not changed. Do not call
source tests current installed-artifact or runtime PASS.

## Budget And Cleanup

Fresh hard stop04:00UTC18November, source commands<=600seconds including failures,
120seconds maximum per pure command plus120seconds final cleanup. One test worker/
numeric thread,RSS<=512MiB, scratch<=32MiB,new retained<=32MiB. Keep RAM available
>=512MiB,inodes>=10000,disk>=5GiB plus full64MiBremaining allowance. Two disjoint
source writers may work, but close before seal; no financial/build/timing worker.
Private lane `.maturin/q121-16-7/attempt-001/package-wrapper-work-source-01`;
only its inactive synthetic pytest/temp scratch is disposable. Preserve every
source/preimage/full test log/JUnit/FAIL/artifact/data/alpha/env/offline cache.
On failure save evidence, diagnose and register a narrow successor before unused
work; no automatic finance retry, network,push/CI/release or phase promotion.
