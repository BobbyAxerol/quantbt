# Q121-16.6 - Public Controls Fixture Successor

## 1. Status And Scope

**SOURCE_FIXTURE_CLOSURE_PASS / FULL_OUTPUT_ADMISSION_HELD.** Approved fixture
repair, exact prior-node reuse, remaining pure tests, eleven-request manifest,
architecture and host cleanup are complete. This closes the negative-test
fixture, not native financial controls or Q121-16.6 as a whole.

## 2. Baseline And Candidate

Baselinec30378e, original source seal1369pins and97PASS/1FAIL retained unchanged.
Successor1677pins includes old evidence and exactly one original source-pin
invalidation: the approved test fixture. Byte comparison againstc30378e proves
only two added lines: assert read-only mode and unlink this synthetic file entry
before recreating corrupted bytes. Publisher/core/Rust/request/economics unchanged.
Exact wheel remains SHA256
`6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0`.

## 3. Planned Versus Actual

| Gate | Actual |
|---|---|
| Narrow fixture repair |PASS; corrupt only its own scratch directory entry, no chmod/publisher change. |
| Prior97PASS reuse |PASS; all other original pins unchanged, exact complete setup/call/teardown and log identity verified. |
| Previously failed/missing tests |134freshPASS,97explicitly deselected/reused, zero skips or failures in successor. |
| Fixed proposal manifest |11typed requests exported, every request hash independently checked. |
| Architecture |PASS current module ownership/import boundaries. |
| Host cleanup |PASS, scratch0 and preserved hashes. |
| Native/accounts/build |NOT_RUN / NOT_AUTHORIZED. |
| Complete output/error/JSON certificate |HELD; no synthetic-to-native promotion. |

## 4. Authority And Public Surface

No financial authority or endpoint change. Existing native CarrySession is the
only account authority. Current work only repairs an authored negative fixture
and verifies source/cold behavior. Reused tests are not new account executions;
native getset descriptors and synthetic arrays are not native ownership evidence.

## 5. Methodology And Economic Contract

The six original literal money controls remain unchanged: paid/unpaid/insufficient
USD, stop-first dual touch, partial reversal and residual exit. Eleven proposed
account variants include score/compact and identical-prefix future mutations.
USD/index-point product, grids, fees, capital, FX and clocks are unchanged.
Expected values remain arithmetic goldens, not measured economic outcomes.
No active carry hedge/coordinator is proven by distinct instrument identifiers.

## 6. Tests And Original Divergence

134freshPASS =18output nodes (including repaired node) +101controller-contract
nodes +15funding-input nodes. Reused97PASS =37request/oracle +60output nodes.
Combined usable current coverage is **231distinctPASS**. Historical execution
counts are232calls:97originalPASS +1originalFAIL +134successorPASS. The oldFAIL
is not erased or counted as a second successful node.

The repaired negative node now verifies its blob has no write bits, replaces
only that scratch entry, and observes hash rejection. Remaining tests cover
retention binding, missing fields, incomplete/getter/error custody, unchanged
caps, strict typed ingress and controller/exclusive clock contracts. No new
failure in this successor. Full logs/JUnit/durable node reports are retained.

## 7. Outcome Interpretation And Admission

The fixture no longer blocks the registered source gates. Manifest173,232B,
SHA256 `a5ccfad2a5b7a754ecf63bf490e2d4b5d6112e555abe5173b5add805d939544c`,
contains11exact requests and literal goldens. B10/B11 prefix hashes agree;
all11hashes independently match canonical JSON serialization. Controller
configuration admission counts are5--12rows per request, not a complete wire
bound or an observed audit row count. Manifest size is request evidence, not
financial-result JSON size. Native pilot readiness remainsfalse.

## 8. Performance And Resources

Fresh grant first read14:20:56UTC, hard stop14:40:56UTC (21:40:56Vietnam),
20minutes/120command seconds. Pure3.737542s, architecture0.917897s,
cleanup0.487664s plus20s metadata allowance =25.143103s charged. Historical
35.969337s stays charged separately; combined ledger61.112439s, not a reset.
Peak ownedRSS114,966,528B. Combined retained4,235,264B at cleanup/8MiB;
scratch512,000B measured before cleanup/64MiB. No performance speedup claim.

## 9. Cleanup And Preservation

Host170PIDs/2089protected files, no busy owner, all hashes unchanged. Only
registered ignored synthetic scratch was removed:50files and9internal symlinks,
unlinked without following. Allocated512,000B removed, observed free increase
499,712B during cleanup; scratch0, free10,795,814,912B at receipt. No attribution
of unrelated disk changes to this cleanup. Original FAIL/log/JUnit/source,
wheel, caches, environments and real data remain. No sandbox cleanup retry.

## 10. Debt And Limits

Approved fixture/reuse/source-gate work is complete. Independent remaining
requirements stayHELD: source-closed complete nested output/error/public-JSON
certificate, actual native getter/copy/prefix/retention/accounting controls,
active carry coordinator, full long-audit capture, five joint replays and missing
visual roles/rendering. Do not describe these as all fixed by231source tests.
Native caps and the unrelated Packet A financial JSON waiver are unchanged.

## 11. Next Decision

[Next bounded output proof](PACKET_B_PUBLIC_CONTROLS_OUTPUT_PROOF_PROPOSAL.md)
proposes source/cold work only for the exact eleven-request manifest. Runtime
remains separately approved after its complete output gates. No16.7/build/
CI/release starts automatically; long full-audit design is separately held.

## 12. Review And Rollback

Parent reviewed the exact two-line diff, byte-level reuse certificate, new/reused
counts, manifest hashes and host cleanup. No independent financial or installed
consumer certification is claimed. Rollback preserves the original source in
c30378e and every failed receipt; unrelated owner plan hunk is excluded.

## 13. Artifact Index

`.maturin/q121-16-6/attempt-001/public-controls-source-02`: `entry.json` with
reuse proof and97deselected IDs, pure/architecture intents/logs/receipts,
`pure-junit.xml`, `pure-nodes.json`, durable nodes, `fixed-controls.json`,
`cleanup-protected.json`, `scratch-inventory.json`, `host-cleanup.json`.
Machine facts: [packet_b_public_controls_successor_result.json](packet_b_public_controls_successor_result.json).
