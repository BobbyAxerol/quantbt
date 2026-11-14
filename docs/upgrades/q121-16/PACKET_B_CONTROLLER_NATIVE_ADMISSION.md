# Packet B Controller Native Qualification Proposal

**AWAITING_OWNER_APPROVAL.** Q121-16.6 only; not financial pilot authority.
Entry evidence: [source report](PACKET_B_CONTROLLER_SOURCE_REPORT.md), linked
guide/contracts and final source pins. Old native wheel is historical only.

## Gated Scope

1. Seal source, exact toolchain/dependency/cache inventory and this grant;
   implement/test a bounded harness and negative guards before compilation.
2. Run Rust tests offline for engine and affected dependent/FFI targets, retaining
   complete output, every failure and actual counts. Nine authored controller
   tests must actually execute. Check default traces and failure/rollback cases.
3. Only after PASS, build one release-default native wheel; seal output/RECORD
   and verify version, loaded origin, API/ABI, capability and class surface in
   a fresh disposable target outside checkout.
4. Source/architecture and host PID/FD/maps cleanup, retaining artifact and all
   receipts. No financial execute/session call from Python, optimizer, market
   replay, network/download, CI/push/release or phase transition.

Rust test fixtures can execute native financial code inside test binaries;
this grant is not evidence for any Python pilot or long strategy account.
No automatic retry, production fix or rebuild after a new failure: retain it
and report the precise successor scope. Never relabel syntax checks as tests.

## Proposed Budget And Exit

Fresh grant: 45 minutes wall, 1,800 command seconds cumulative, at most 900 per
command; one worker/numeric thread, owned RSS <=2 GiB, scratch <=4 GiB and new
retained <=32 MiB. Before every heavy step require >=5 GiB free plus remaining
peak scratch/output forecast and >=512 MiB RAM available. Current free disk
10,755,076,096 B is only an observation, not future launch admission. Do not
delete raw/evidence or claim unmeasured disk savings. Inventory exact disposable
paths before use and remove them only after host ownership/hash checks.

Exit requires actual Rust tests, exact artifact/handshake, default compatibility
and cleanup PASS, with remaining uncertainty explicit. Controller full-audit
long-horizon bounds remain HELD; this package neither raises their cap nor runs
the five accounts. Tiny runtime controls and rendering are separately admitted.
