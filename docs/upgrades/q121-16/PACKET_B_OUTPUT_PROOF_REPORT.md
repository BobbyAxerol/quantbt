# Q121-16.6 - Fixed-Control Source And Cold Output Proof

## 1. Status And Scope

**PARTIAL_288_PASS_1_METADATA_FIXTURE_FAIL / OUTPUT_ADMISSION_HELD.** This approved
source/cold grant stopped at its first failing test. No automatic repair or
retry followed. Q121-16.6 remains open; native/account/build and16.7 are not
authorized by this grant. The previous231PASS and original FAIL remain intact.

## 2. Baseline And Candidate

Baseline0bbfaca; source-only seal1792pins, including the unchanged controller
wheel/source and prior231PASS custody. Wheel SHA256 remains
`6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0`.
The exact eleven-request manifest remains173232B/SHA256
`a5ccfad2a5b7a754ecf63bf490e2d4b5d6112e555abe5173b5add805d939544c`.
No core, Rust, publisher, request, recipe or economic authority was changed.

## 3. Planned Versus Actual

| Gate | Actual |
|---|---|
| Authenticate current emitters/source/wheel and all11requests |18new inventory/bound tests PASS. |
| Full authored financial packet with independent joins |268new golden/mutation/missing-field tests PASS, one authored paid_open scenario. |
| Metadata lowering and static adapter agreement |First2report tests PASS; remaining report tests not certified. |
| Pure suite |288PASS/1FAIL; stopped at invalid metadata fixture. |
| Aggregate field/report certificate export |NOT_RUN; requires the full pure suite to pass. |
| Architecture |NOT_RUN; pure prerequisite failed. |
| Host cleanup |PASS; source/evidence hashes unchanged, scratch0. |
| Actual-native/getter/account/build |NOT_RUN / NOT_AUTHORIZED. |
| Complete normal/error/history/report bound |HELD; no source-completion certificate. |

## 4. Authority And Public Surface

New helpers are research-only inventory, declared-layout, authored-golden and
report-domain modules. Source/hash reconciliation does not load the wheel or
execute any account. Actual-native acceptance in the existing capture wrapper
remains HELD. Native CarrySession remains the sole financial authority.

## 5. Methodology And Economic Contract

The paid_open authored tree uses the existing cold public adapter and literal
money oracle:1000lots at100, fee0.04USD, USD cash1000.96, USDT cash19000,
NAV20019.96 at declared FX1.001. Tests independently join actual-report-shaped
fill IDs, fee journal, position journal and controller audit by identity, with
Decimal arithmetic and mutation negatives. These are synthetic expected values,
not observed returns or economic superiority evidence.

History is explicitly checkpoint-only, `complete=False`. Full packet capture
and immutable byte-for-byte roundtrip do not turn this into complete native
chronological history. The other ten proposed native cases have not executed.

## 6. Tests And First Divergence

288freshPASS =18inventory/bound +268authored packet/negative +2metadata tests.
231priorPASS were verified by unchanged source/evidence pins and complete
setup/call/teardown receipts, not rerun. These sets are disjoint:519distinct
valid nodes, **not519account runs**. There are two retained historical/current
failed test calls across these source rounds, not erased by cleanup.

The first failing node is
`tests/q12116/test_controller_output_reports.py::test_lowering_is_source_faithful_for_initial_risk_and_historical_funding`.
It tries constructing a controller request without `initial_risk`. The typed
envelope invokes `order_bar_controller._binding`, which correctly raises
`TypeError: controller requires typed initial native gross risk` before the
metadata helper is called. This is a new fixture/contract mismatch, not evidence
of incorrect financial accounting. No guard was weakened to make it pass.

## 7. Interpretation And Unresolved Bounds

Current financial/order/history getter rosters reconcile against source from
the retained wheel, including controller, business responses and report
frontiers. Fixed-request metadata agrees with the current static adapter on
the authored tree. The complete synthetic packet passes literal-money and
cross-component checks; no mismatched codec-only economics were substituted.

Declared row capacities are not semantic bounds on successful completion.
Generated dispatch/carry traces/postings, full history completion, report count
induction and partial/error traceback/attribute closure still require proof.
Remaining report-layout/JSON and source-mutation tests did not run after the
first failure. Aggregate export did not run. No full-output fit/PASS or actual
overflow is inferred from a small authored packet or conservative declarations.

## 8. Performance And Resources

Grant14:31:20--15:01:20UTC,30minutes/180command seconds. Pure command9.151305s;
cleanup0.544101s plus20s metadata allowance gives29.695405s charged. Historical
61.112439s stays recorded separately: combined90.807845s. Peak ownedRSS
122986496B; no performance speedup claim. Retained4485120B/8MiB at cleanup,
registered scratch69632B/64MiB before deletion. No resource cap was raised.

## 9. Cleanup And Preservation

Host166PIDs/2665protected files,0busy and every protected hash unchanged.
Only five inactive synthetic scratch files and one internal pytest symlink
were removed; the symlink was unlinked without following. Allocated69632B
removed; observed free increase65536B, scratch0, free10773602304B at receipt.
Source, wheel, prior FAILs, logs/JUnit/durable nodes, caches, environments and
real data were preserved. No sandbox PID-view retry or unrelated cleanup.

## 10. Debt And Limits

The current metadata fixture and report qualification remain open. Complete
native normal/error/history/public-output certification is still HELD. This
grant does not close actual funding/getter/prefix/retention controls, active
carry coordinator, long full-audit capture, five joint replays or visuals.
Native256arrays/256KiBheader/4MiB, financial256KiB/public2MiB and controller
16384audit-row caps are unchanged. Packet A's separate waiver does not apply.

## 11. Next Decision

[Narrow fixture successor](PACKET_B_OUTPUT_PROOF_FIXTURE_SUCCESSOR_PROPOSAL.md)
requests only source/cold work: retain the correct typed ingress, repair the
test's unreachable assumptions, reuse unaffected PASS nodes, run missing
qualification then architecture/cleanup. Native execution still needs separate
admission after all relevant output gates, with no automatic16.7/CI/release.

## 12. Review And Rollback

Two bounded source-only sidecars authored the golden/report modules; parent
reviewed their source before sealing. They did not run tests or accounts.
The retained test failure is not an independent-review PASS. New helpers remain
unpromoted research code; old source/receipts and the unrelated owner plan edit
are preserved. No installed or financial runtime parity is claimed here.

## 13. Artifact Index

Ignored lane `.maturin/q121-16-6/attempt-001/controller-output-proof-01`:
`entry.json`, pure intent/log/receipt, `pure-junit.xml`, `pure-nodes.json`,
durable per-stage nodes, `cleanup-protected.json`, `scratch-inventory.json`,
`host-cleanup.json`. Aggregate certificates and retained authored-packet export
were not produced because their pure prerequisite failed. Machine facts:
[packet_b_output_proof_result.json](packet_b_output_proof_result.json).
