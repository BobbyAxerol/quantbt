# Packet A Source Qualification Report

**SOURCE_IMPLEMENTED / PURE_AND_ARCHITECTURE_PASS / RUST_AND_NATIVE_NOT_RUN.**
This is a source-only child result under Q121-16.5, not closure of G01--G03 or
the phase. [Admission](PACKET_A_SOURCE_REGISTRATION.md),
[contract](PACKET_A_RESPONSE_CONTRACT.md), and
[original literals](parent_package_expected_traces.json) define the scope.

## Implemented

- Frozen modeled response inputs and strict transport registration; identities,
  revision/action namespaces, event budgets and content-specific capabilities.
  Recorded execution mixing remains rejected.
- Selected-command local preflight and deferred canonical place/cancel response;
  no fill/fee/posting injection, no margin/price-rule change. All financial
  mutations still use the existing account/journal/lifecycle owners.
- Optional absolute protective-stop expiry, default parent GTD unchanged; TP
  deadline and existing bounded retries remain separate.
- Native/client report-applied and post-dispatch snapshots, owned account/order/
  actor views, distinct committed-report versus dispatch clocks, preflighted
  capture capacity, complete named JSON explanation through the existing result.
- Rust source tests for response identity/clocks, deferred rejection, pending
  cancellation/late fills, exact spot amounts, ownership/prefix comparisons,
  default behavior, expiry and FFI input validation. **None compiled or run.**

Read-only sidecars identified source defects before seal: tuple destructuring,
report versus event clocks, same-clock response ordering, missing guard pins,
prelaunch failure receipts and ambient pytest options. These were corrected
before qualification. They are not additional passing runtime witnesses.

V1 deliberately rejects delayed exchange effects (`effective_at != available_at`)
and same-timestamp declared acknowledgement. Client receipt may be later.
All approved literal clocks still fit. P06's named corrective cancel uses an
explicit accepted response at8, because native-locus default actions are local;
the client latency setting alone would not establish6 ->8.

## Original Executed Evidence (Retained)

Source entry: `.maturin/q121-16-5/attempt-001/packet-a-source-01/entry.json`.
825source/dependency/protected pins;29historical runtime pins changed by the
authorized source patch, recorded in an invalidation map. Original native/core
artifacts, original goldens and the historical runtime entry remain unchanged.
They do not certify the new source or new capabilities.

| Gate | Result |
|---|---|
|Rust syntax formatting, new modules |Completed; no compilation/typecheck claim |
|Pure run |82PASS,1FAIL, remainder of six-file roster NOT_RUN |
|Architecture |NOT_RUN: dependency requires complete pure PASS |
|Rust unit/FFI tests, exact wheel |NOT_RUN / not authorized |
|Native accounts, pilot, optimizer, benchmark |0 / not authorized |
|Network, CI, push, release |0 / not authorized |

Pure receipt: `commands/pure/receipt.json`; full log, JUnit, durable node reports
and aggregate `pure-nodes.json` are retained below that entry. Pure wall
3.093778812s; peak owned RSS113,537,024B (below512MiB); no guard failure,
native import or financial account. An82PASS prefix is not the whole suite,
capability/expiry/reporting/native-parity certification, or engine no-leakage.

## Retained Failure And Approved Recovery

`test_response_cannot_precede_setup_or_known_command_dispatch` still contains a
positive fixture with dispatch10 / effective=available10 / received12. The new
V1 guard correctly rejects same-clock acknowledgement. That positive fixture
was not updated when source ordering was made fail-closed; this is a test-fixture
defect, not evidence that native accounting failed.

Recommended correction is limited to that positive fixture: economic10,
effective=available11, received12, with matching assertion. Keep the explicit
negative same-clock test, production/Rust/guards,82valid PASS, failure, costs
and source entry. A separately sealed source-only successor should execute the
corrected node and unqualified remainder, then architecture/cleanup; no account
retry or build. The owner approved this exact fixture recovery. Original600command
seconds /19:54:01UTC deadline remain, no reset. Original source bytes were
preserved before the approved fixture/controller successor edits.

## Current Successor Result

Successor `.maturin/q121-16-5/attempt-001/packet-a-source-02/entry.json`
seals1083pins, including the original entry, failure/log/JUnit/node evidence and
the two pre-recovery source copies. All old production/Rust pins are unchanged.
The test AST outside the corrected function matches the original. Only the
approved clock/assertion fixture and source-only continuation harness changed.

- **220new PASS +82reused PASS =302distinct passing tests**, no skipped or
  unqualified nodes left in the six-file roster. The original failed attempt
  remains:303call attempts overall, including that1historical FAIL, not a clean
  first-pass history. Reused nodes are explicitly deselected, not rerun.
- Pure command2.807934425s, peak owned RSS113,917,952B. ArchitecturePASS,
  command1.027967113s, peak49,303,552B. Both have zero guard failure/native
  imports/accounts. This is cold/source evidence, not Rust typecheck or parity.
- Cleanup initially rejected pytest's internal `...keep_icurrent` symlink.
  With separate owner approval, host ownership and exact in-scratch target
  were verified, the link alone unlinked without following it, then normal
  cleanupPASS. The original cleanup failure and inventory remain retained.
- Final cleanup181hostPIDs/0busy,1083pins unchanged, scratch0;24,576allocated
  disposable scratch-file bytes removed, observed disk delta+94,208B. Retained
  allocation before the cleanup receipt3,104,768B, below32MiB. No build,
  environment, installed consumer, artifact or source was removed.

The accounting equations/defaults were not changed by this recovery, but
**financial/default parity remains NOT_RUN**, not assumed from code inspection.

## Original Resources And Cleanup (Retained)

[Host cleanup receipt](../../maintenance/Q121_PACKET_A_SOURCE_CLEANUP.md):
172PIDs checked,0busy,825source/protected pins unchanged, scratch0. Scratch had
no files; no file-byte reclamation claimed. Observed free-space delta+4096B is
not a broad cache cleanup. Retained before cleanup receipt1,232,896allocatedB,
below32MiB. Both sidecars closed; no environment, consumer, build cache or data
deleted. All source, artifacts and PASS/FAIL evidence retained.

Recorded command-cost upper is30s metadata/format/seal allowance plus
3.093778812s pure and0.286405883s cleanup =33.380184695s of600;30s is an allowance,
not measured financial runtime. No forecast or speedup claim is made.

## Next Decision

The fixture recovery and source/pure/architecture gates are complete. Next
request execution approval for the now-prepared
[Rust/build/exact-wheel admission](PACKET_A_NATIVE_QUALIFICATION_ADMISSION.md).
The owner approved its preparation only; no Rust/build/native operation is
authorized or executed by this source-only receipt or that metadata inventory.
Full artifact-bound capture roster and output admission must be requalified for
the new getters. Exact G01/P04, G02/P05, G03/P06, native ownership/default parity
and suffix mutation still need their separately admitted public witnesses.
Packet B--D, Q121-16.6--16.8 completion, CI and release are not activated here.
