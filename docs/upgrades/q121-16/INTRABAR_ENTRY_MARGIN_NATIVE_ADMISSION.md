# P0 Exact Native Entry-Margin Qualification

19 November 2026 UTC; baseline `56dc731`. Continue the
[approved P0--P3 amendment](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[policy contract](../../contracts/intrabar_entry_margin_v1.md),
[source result](INTRABAR_ENTRY_MARGIN_REPORT.md),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [completion authority](COMPLETION_EXECUTION_CONTRACT.md).

## Contract And Source Before Runtime

Build one default-feature native 0.4.4 wheel offline from exact source; do not
overwrite or relabel previous wheels with the same version. Isolate/stage this
artifact, verify RECORD/origin/hash/product handshake and policy schema 1 before
any account. No core wheel, installation into the main environment or publication.

The only production adjustment permitted here is consuming/validating the
effective policy reported by native output in the public adapter. Missing or
mismatched corrected policy must not be reported as though the caller's contract
proved execution. Preserve legacy metadata shape; retain raw committed output
before this validation. Tiny source tests prove matching and negative cases.
No fee, sizing, clock, account, Rust or optimizer changes are planned.

## Exact Work Roster

1. Revalidate the prior 104 full Python/compiled-Numba outputs and their exact
   owner source, test and binary dependencies. Do not rerun those accounts.
   Hydrate all 52 paired fixtures without editing prices, quantities, policy,
   session or fees. Reconstructed market signature must match before execution.
2. Run those 52 cases through the real Rust intrabar adapter/prepared request,
   one native execution per public-helper call. Compare every dense path,
   actual fill, fee, funding, IM/MM, status and effective policy with the saved
   reference/Numba outputs; reconcile accounting independently from captures.
3. Five direct executions: score/compact/truncated-audit on one registered
   three-fill reversal, then two runs of the same immutable admitted request
   across cache clearing and detached-output mutation. Fresh execution state is
   required; this is not a segmented/reset session API claim.
4. Four facade executions: regular/session x direct/prepared endpoint using the
   same registered admitted fixture and exact policy. Preserve caller contract,
   actual native policy and full public result. Expected comparison reuses the
   corresponding saved source outputs, not a fresh reference run.

Total ceilings: **61 native executions**, 56 public helper/facade invocations
plus five direct calls; zero optimizer, reference or Numba financial reruns.
Schema/unsupported-policy preflight and getters make zero-account calls.
Actual constructor/execute instrumentation forwards unchanged inputs to the
exact native class; it may capture, not simulate or replace financial results.

Capture complete numeric native payload before public adaptation/assertions;
capture complete public object or exception before oracle. Retain every
failure/debit and do not retry financial executions. Independent cold recovery
may reuse a committed packet only with a diagnosed adapter/oracle correction.
Native caps remain 256 arrays/256 KiB header/4 MiB raw, financial JSON 256 KiB,
public object 2 MiB. Overflow is retained and stops the lane, not truncated.

## Resources And Exit

Opening read 04:58:15 UTC; 90-minute wall ceiling. Source commands <=300 seconds;
offline build/qualification <=1,800 seconds, <=900 per command; controls/cold
<=600 seconds, <=120 per account. One worker/numeric thread, RSS512MiB source/
2GiB native, RAMavailable>=512MiB, scratch<=4GiB, retained<=128MiB plus16MiB
publication; disk reserve>=5GiB plus whole remaining forecast. Writers close,
then source/format/architecture/reuse gates, one native producer, exact surface,
controls/cold and host ownership/hash cleanup. Preserve exercised artifact,
outputs, logs, source preimages and all failures; no network/CI/push/release.

PASS is limited to these source-core/exact-native routes and bounded fixtures.
Installed core pair, broader WFO/chronology, public multi-TP, P2/P3, parent16.7/
16.8 and default migration remain required. Old warnings and INCONCLUSIVE
performance are not silently promoted by this correctness qualification.
