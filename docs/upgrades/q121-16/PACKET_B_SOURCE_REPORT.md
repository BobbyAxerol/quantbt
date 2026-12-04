# Q121-16.6 - Joint APF Source And Admission Report

## 1. Status And Scope

**SOURCE_COLD_PASS / ACTUAL_JOINT_REPLAY_HELD / PHASE_PARTIAL.** The owner
approved the remaining shared-capital/APF, numeraire and presets, then separately
approved preparing bounded FX acquisition admission. This tranche implements
the read-only comparison/reporting surface and entry guards. It does not claim
the TA/carry composition adapter exists or that the five accounts have run.

[Facts](packet_b_source_result.json),
[source admission](PACKET_B_SOURCE_ADMISSION.md),
[public API](../../diagnostics/APF_JOINT_REPLAY.md),
[composition gates](PACKET_B_COMPOSITION_AND_NEXT_ADMISSION.md),
[preset inventory](PACKET_B_PRESET_INVENTORY.md) and
[FX admission](PACKET_B_FX_ACQUISITION_ADMISSION.md).

## 2. Baseline And Candidate

Start `171f62c`; admission `9b645ed`; source `38607de` on the approved
`feat/v1.2.1-economics-apf` branch. Core/native remain unpublished candidate
1.2.1/0.4.4. Rust, financial backends/accounting, strategies, samplers and Ridge
are not modified. No native wheel or core artifact is rebuilt or installed.
The unrelated owner marker in `upgrade/implement.md` remains unstaged.

## 3. Planned Versus Actual

| Work | Actual disposition |
| --- | --- |
| Qualified archive/frame/folder/CLI paths | Reuse N03 facts; no payload decode or rerun |
| Joint-account comparison reducer/report | Implemented and cold-tested through the existing APF service |
| Common capital, alias, source/role/FX gates | Tested on literal synthetic account paths; not simulated accounts |
| TA/carry coordinator and native-currency funding | Required implementation/contract dependency remains open |
| Actual five unique account requests and nine-coordinate empirical results | NOT_RUN; no finance grant activated |
| Preset coverage | Existing 108 exports inventoried; five new projection tests; no new render |
| FX data | Admission prepared as approved; HTTP/download NOT_RUN |
| Architecture, review, custody | PASS in the source tranche; all old failures retained |

## 4. Authority And Public API

`APFJointReplayPlan` and `APFJointReplayCase` bind named cases, direct aliases,
unique request/run identities and common opening/market/coordinator provenance.
`QuantBTDiagnostics.compare_joint_replays` uses the existing catalog/snapshot,
normalizer, MET/ES and inference services. Raw immutable bundles are bound to
normalized evidence IDs for gross-flow admission. There is no new account,
matcher, WFO scheduler, financial bridge or automatic allocator.

The returned APFResult adds `joint_replay`; existing full/public JSON,
Markdown and canonical APF view-data read the same retained values. Caller
receipt strings do not authenticate native matching or policy ownership:
`execution_verified=False` and `automatic_execution=False` remain explicit.

## 5. Methodology And Units

The original 2022/2023 common-capital question, five unique requests and
Preplace10 alias are unchanged. No empirical outcomes are opened here. The
new cold API uses a fixed-opening-capital contract: gross external deposits
and withdrawals are rejected, including offsetting flows with period net zero.
Reconciled internal transfers remain internal; investment costs are not
neutralized or charged twice.

DD inference is explicitly `period_endpoints_v1`, as in the registered daily
question. It is not intraperiod maximum DD. Retained original unit marks and
their full-run peak fields stay separate from window-reset DD diagnostics.
Normalized equity is labeled `unit_NAV[currency]`; physical reporting-currency
marks remain separately named. FX changes reporting values, not native capital
or risk identity, and does not fund USD fees. Reducer failures keep their status
and block inference instead of disappearing into an empty successful summary.

## 6. Tests And First Divergences

Final `packet-b-source-07`: **98 current parents PASS**, zero test failures or
skips. This is 44 new parents (39 joint comparison, five preset projections)
and 54 existing return/flow/FX/revision parents rerun as targeted regressions.
Not 576 independent experiments: earlier source iterations overlap and retain
their original receipts. Final architecture PASS; 835 pins include imported
test helpers, source, guides, exact unchanged native artifact and custody tools.

Commands: `.venv/bin/python -B -m tools.q121_runtime.apf166_source`
with `seal 7`, `pure 7`, `architecture 7`; no native/optimizer/runtime I/O in
the cold workers. This isolates actual submodules from eager engine facades;
it is not installed or top-level-facade qualification.

Literal controls include: five 20,000-USDT account paths with paired mean
deltas 0.001/0.001/0.004; aliases do not add runs; CI family=9 with common
resampling indices. A 0.984 terminal FX factor gives 19,680 USD from unchanged
20,000 USDT. An internal-transfer boundary has retained DD25% while endpoint
DD0%; a pre-window peak leaves original mark DD25% but window-reset DD0%.
All are authored oracle fixtures, not economic backtests or observed trades.

The first source worker stopped during collection because eager package
initialization reached a ctypes-loaded dependency forbidden by the cold
boundary. No tests/account ran. The successor uses real cold submodules with
proper package metadata; it does not weaken the native/network denial.

Independent review found three source issues: DD basis disclosure, normalized
NAV money labels and discarded reducer status. A follow-up distinguished
original peak fields from reset diagnostics. All were corrected and have
regressions; gross-flow concealment was also closed with raw-source binding.
Final reviewer inspection reported no actionable remaining source findings.

## 7. Economics

There is **no new contribution, Sharpe, strategy edge or diversification result**.
The actual shared experiment is not run. N03 annual standalone facts retain
their original scope and are not converted into executed allocation contrasts.
The source API can now report supplied paths without mixing them, but that is
not proof of the missing coordinator or that a candidate improves a portfolio.

## 8. Resources

Twelve registered commands total 55.749350472 s; two host cleanups total
1.155886071 s. Add 60 s declared read-only/seal/metadata allowance and 1 s for
the stopped sandbox cleanup: 117.905236543 s against 600 s. The allowance is
accounting headroom, not individually metered metadata/delegate CPU time.
Peak owned command RSS135,589,888 B (including the failed collector), under
512 MiB; no performance speedup claim. Source wall remains within the
10:03:49--11:03:49 UTC grant.

The reused first meter counted file allocation; final directory-inclusive
inventory is separate. The source wrapper now guards files **and directories**.
Final host cleanup sees 9,699,328 B retained before its receipt, under32MiB,
scratch0 and free disk10,370,613,248 B. Historical file-only telemetry is not
silently rewritten as measured directory-inclusive peaks.

## 9. Usability And Compatibility

Legacy APF calls/defaults are unchanged. New reports label support, aliases,
per-period units, numeraire, blockers and provenance. Missing/stale/future FX,
wrong scope/currency/fee/funding or a missing calendar does not become a
contribution benefit. Public summaries omit private case/request/artifact IDs.
Installed source/artifact qualification is still owned by16.8.

## 10. Open Work

1. Exact original TA/carry schedule extraction and ownership-safe composition
   on the existing native owner, including faithful TA intrabar protection.
2. Admitted USD/USDT reference and explicit finite native USD funding/
   conversion, not a reporting peg.
3. Independently qualified actual writer/accounting/TA/carry controls; then
   measured runtime/output admission for five unique long account requests.
4. Actual paired economic results with the original365-day support, registered
   uncertainty and nine-coordinate family.
5. Frozen representative preset/result/page inventory, remaining artist/export
   witnesses and installed qualification of the newly added APF panels.

These are mandatory completion targets, not dismissed as cosmetic labels.
No16.7/16.8 execution, remote CI or release is activated.

## 11. Next Decision

The owner-approved **FX admission preparation is complete**. Recommend executing
F0 only: <=8 public HTTPS requests/2MiB compressed/4MiB decoded/300s combined,
one worker/RSS512MiB, no credentials, bulk download or finance. Source capability
is unverified until this probe. Present the verified exact data/clock manifest
before F1 and native-currency funding choices. The source composition gates
can be reviewed without changing the original recipes or rerunning an optimizer.

## 12. Review, Rollback And Custody

Read-only preset/ownership reviewers and source reviewer closed. Source
reviewer `01a1d98f-6529-7fc1-b42a-85a64a1a0d3f` performed inspection only; it
did not claim independent execution of the suite. No merge/push/tag/publication.
Rollback is removing the optional new API/projection, not mutating archives.

First cleanup stopped before deletion because the sandbox could not prove
host PID visibility. Its failure is retained as a transcribed operational
record, not an original controller receipt. The original protected manifest
was moved to a distinct custody name; unchanged cleanup then ran on host.
Final host pass checks148PIDs/2629protected files, zero busy owners. Only seven
registered scratch roots were addressed; source/data/artifact hashes remain.
All receipts and pre-review source copies are kept. See
[cleanup](../../maintenance/Q121_16_6_PACKET_B_SOURCE_CLEANUP.md).

## 13. Artifact Index

Final immutable root: `.maturin/q121-16-6/attempt-001/packet-b-source-07`.
`entry.json`, `pure-junit.xml`, `pure-nodes.json`, both command receipts and
`round-cleanup.json` have hashes in the parallel facts file. Earlier six roots
and their failures are historical evidence, not overwritten current receipts.
