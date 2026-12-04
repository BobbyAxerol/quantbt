# Q121-16.5 - Source Bounds And Positive Packet Closure

## Authority

Owner approves the next source-only step after `e53f006`: close output bounds
and positive whole-packet oracle proofs, without raising output caps, dropping
audit, native/account execution, builds, source decoding or phase 16.6.
The [previous report](COMBINED_SOURCE_REPORT.md),
[design/admission](G_REQUEST_ORACLE_ADMISSION.md) and linked detailed guide
remain normative. Preserve all historical FAIL/PASS receipts and costs.

## Work And Exit Gates

1. Authenticate exact requests and reviewed emitter/scheduler sources. Separate
   reachable count bounds, source-enforced rejection caps, successful-completion
   proofs and measurements. Never turn an expectation into a count proof.
2. Replace broad static-schema string domains with exact source-literal domains;
   retain every getter/alias/schema/mask/history/exception field. Dynamic strings
   still need their source/reachability proof. Unknown fields remain fail-closed.
3. Bound algorithm/package command and wake fanout, report/operation/posting
   cardinality and observations over the registered horizon, including failures,
   cancellation, rejected/partial orders and atomically discarded workspaces.
4. Add literal synthetic complete-packet goldens and corruption tests through
   the real shared writer/reader and unmocked oracle. Do not build a substitute
   matcher/account engine or label these fixtures native/observed evidence.
   A source-incompatible oracle expectation must be corrected explicitly before
   seal, not accommodated by a self-fulfilling golden.
5. Seal, collect, pure, architecture, docs, custody and host cleanup in order.
   No automatic retry after a failed sealed gate. Any unproved bound or missing
   positive route remains reported, not waived by this approval.

The research wire contract adds a checked printable-ASCII domain (UTF-8 stays
the legacy default and keeps its prior fingerprint). This refines JSON escape
bounds; it does not cast/truncate values or increase a limit. Oracle corrections
separate order-report financial effects from standalone account reports and
retain all compatible monotone same-clock prefixes, with original tolerances.
Known native ValueError bounds use a fixed five-frame catch boundary; caller
frames do not propagate through that catch. Arbitrary Python/OS failures are
not certified. A future native consumer must use the registered boundary and
validate exact origins, frame/source spans and durable failure custody before
any separately approved mutation; no native admission follows from pure PASS.

## Approved Pre-Entry Recovery

The [seal failure](COMBINED_CLOSURE_SEAL_FAILURE.md) and
[debit](combined_closure_seal_failure.json) remain FAIL, not converted to PASS.
Owner approves adding the four missing old metadata paths to the successor
roster. The source upper carries 617.075622206938 seconds; remaining gate
budget is reduced to149seconds within the original180seconds. No other source
repair or gate retry is authorized by this narrow recovery.

## Resource And Cleanup

Keep cumulative source cap **900 seconds**, carry **586.694416059938 seconds**;
this successor uses at most **180 seconds**, 120 seconds/command, including a
bounded 30-second custody/metadata/cleanup allowance. One test worker/thread,
RSS <=512 MiB; scratch <=32 MiB; old+new combined retained <=2 MiB, whole-phase
nonraw <=96 MiB. Disk reserve >=5 GiB+512 MiB, available RAM >=512 MiB and
free inodes >=10,000. These are tighter scheduling bounds, not a cap increase.

Only `.maturin/q121-16-5/attempt-001/scratch/g-combined-closure-01` is disposable
after host PID/cwd/FD/maps review and custody checks. Retain exact logs/JUnit,
source/input/certificate manifests, prior packets, wheel and environments.
Lane `.maturin/q121-16-5/attempt-001/g-combined-closure-01` is create-only.
Two source-authoring sidecars may edit disjoint goldens/literal modules but
must not execute imports/tests; close both before sealed gates. No staging,
new account, network, optimizer, CI, push or release. Native debit remains
577.6772434144054 seconds and requires a separate grant/admission.
