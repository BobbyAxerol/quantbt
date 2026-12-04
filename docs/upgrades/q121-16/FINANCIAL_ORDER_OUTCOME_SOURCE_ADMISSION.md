# Order-Produced Financial Position Outcomes: Source Admission

22 November 2026 UTC, baseline `9f32dae`, continuing Q121-16.7 EXM-04/05 under
the [completion contract](COMPLETION_EXECUTION_CONTRACT.md). Read
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[shared report](FINANCIAL_OUTCOME_REPORT_SOURCE_REPORT.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). Source/cold only; no new phase or default.

## Prospective Profile And Authority

Extend the financial outcome normalizer to actual order-produced original
PositionFill roots and their Reserve/Release bookkeeping. One physical account,
one native settlement/reporting currency, flat opening Linear inventory; no
external flows, borrowing, funding, correction or other product income. Admit
initial/terminal obligations only when discharged: no opening reservation and
no remaining terminal reserved amount/resource. Open positions and partial
reductions still remain open outcomes, not closed actions.

Join positions and signed fees by actual operation/source identity, not a zip
against all operations or a task/correlation arithmetic guess. Reuse the exact
native-count episode projector; no price/basis PnL reconstruction. Native
generation is a committed-batch counter, not the number of operations. With the
complete original history retained, generation is zero only for empty history
and otherwise lies between one and its root count, by the existing native
commit increment and history append rules; do not require equality. Original
nonzero fill count must match the admitted financial fill population. Keep
explicit native order/report to operation links, including null links, and
validate owner/generation/frontier context. Carry/global frontiers must cover
committed availability and the last dispatch; actor frontiers cannot outrun the
global clock, including microsteps. Native ingress still requires received >=
available, but future receipt metadata does not imply current client knowledge.
Missing or contradictory joins are
unavailable/invalid as appropriate, not empty complete trades.

Validate Available and Reserved cash journals independently, then exact
`delta(Available + Reserved) = realized delta - signed fees`. Reserve/Release
transfers are not PnL. Zero-posting release is legal. Validate reservation
resources and their joins against committed rows; do not implement another
buying-power, risk, matching or account engine in Python. Unsupported reservation
consumption/remainder tuples remain explicitly unavailable unless their complete
existing native resource facts are reconciled. Standalone order execution and
no-op/real user callback output share this financial projection contract; the
request witness does not claim arbitrary Python callback authentication.

Allow only the declared order V1 metadata/profile alongside existing static V2
reporting. Retain V1/score hot-path behavior and shared statistics. Do not infer
economic action completion from position flatness, package flags or task IDs.
Corrections still need native per-fill restatement. Funding has existing trace
clocks but needs a bounded complete entitlement-time join; it is not allocated
at payment or to whichever trade happens to be open. Carry-in lifetime and
foreign-currency authority remain separate mandatory work where applicable.

## Implementation And Gates

Three existing-file preimages are saved before edits. A disjoint worker owns
only the order normalization module and its focused tests; parent owns source /
producer integration, report tests and custody. Close writers before seal.
Test literal full close/partial/reversal/loss/rebate, interleaved instruments,
Reserve/Release including zero postings, cash/resource/link contradictions,
generation batch semantics, remaining obligations and unsupported costs. Reuse
existing reducers and test first-profile compatibility, two-pass identity and
JSON statuses. Cold-read existing packets without executing an account or
attaching new execution witnesses. Existing order packets with carry-in stay
unavailable; do not change them to an eligible positive control.

Actual public/installed qualification is a separate, combined short-control
admission after source gates; do not rerun completed optimizers/studies or old
accounts only for another receipt. Source evidence is not runtime evidence.

## Resources And Exit

Lane `.maturin/q121-16-7/attempt-001/financial-order-outcome-source-01`, parent
the shared-report final protected delta/terminal and its post-custody validation
plus both logs. New source600command seconds, <=180 per command; one worker /
numeric thread, RSS512MiB, scratch64MiB, retained64+16MiB; disk>=5GiB plus entire
remaining forecast, RAMavailable512MiB, inodes10000; hard stop22November12:00UTC.
This new source allowance does not erase parent260.023seconds or any prior cost.
Zero native imports/accounts/sessions/JIT/build/optimizer/network/CI/release.

Pure/negative, source-bound compatibility, cold and architecture gates precede
report/publication. Retain all FAILs and exact preimages; diagnose and register
in-scope successors before changing a failed expectation. Host two-pass complete
inherited hashes and PID/FD/maps checks, exact ignored inactive scratch cleanup,
artifact/data/private-source/owner-hunk preservation and a local coherent commit
are mandatory. Wider authority/current public/16.7/16.8 remain OPEN.
