# Q121-16.5 - Combined Source Binding And Separate Native Admission

## Status And Decisions

**PROPOSED, NOT EXECUTION AUTHORITY.** The owner approved completing the
[source review](REASON_SOURCE_CLOSURE_REVIEW.md) and writing this admission,
not running accounts. Follow the
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16)
and the immutable [request/oracle design](G_REQUEST_ORACLE_ADMISSION.md).
Source review is complete; executable binding/cold prerequisites are not yet
qualified. Existing certificates still return false actual-source/complete-
output/native flags. No automatic grant arises from311 prior pure PASS.

Recommended approval can cover **A then B conditionally**, or A only. B must
not start unless every A gate is PASS. First new failed sealed gate stops,
retains full output and charged cost; no automatic retry/repair/new request.
Q121-16.5 remains OPEN and16.6/CI/build/network/release remain outside scope.

## A - Bind And Qualify Source/Custody Without Accounts

1. Add an opt-in research source-proof binding, not a core/Rust change or a
   silent change to the default/historical certificate. Bind the reviewed198-
   file source-set digest, complete old source manifest plus explicit current
   helper deltas, seven exact request hashes, lexer/review registration and
   exact wheel/capture-layout hashes. No digest refresh to accept new source.
2. Reject changed source/module roster, alias/symlink, unrecognized request,
   arbitrary reason ingress and absent proof before mutation. Preserve128-byte
   reasons,256-byte outstanding,1024-byte known exception and the original
   256-array/256KiB-header/4MiB/depth24 output ceilings. Runtime capture must
   still enforce them. Source proof is distinct from native conformance.
3. Authenticate/reuse311 PASS under their exact dependency scopes; do not
   rerun them merely for a new total. Seal a targeted roster of at most40
   cases before execution: proof positives/mutations, all seven output fits,
   whole-packet positive prerequisites still missing for the non-D04 cases,
   and writer/custody/failure negatives. Reuse D04's current saved synthetic
   packet and existing codec/corruption tests only where dependencies match.
4. Require independent source-derived expected clocks/buckets/positions and
   ID joins for each remaining complete packet; a component-only positive or
   generic FAIL assertion is insufficient. Do not import a native module,
   construct an endpoint/account, decode market data or build a wheel in A.
5. Complete architecture, source/cost/custody reconciliation and host cleanup.
   Emit a **new** opt-in certificate with reviewed source closure only after
   these gates. Keep native conformance NOT_EVALUATED. B still needs its
   explicit owner execution grant and fresh pre-call checks.

**Requested A grant:**40s total including preparation/tests/architecture/
cleanup/metadata, one worker/thread, RSS512MiB, scratch32MiB, **new retained
128KiB**, create-only lane `g-reason-binding-01`. This is a separately approved
successor allowance, not reset of the old90s grant. Carry source853.132880s;
upper after A893.132880/900s. If a complete roster/evidence forecast cannot
fit, HOLD before launch. Preserve every prior FAIL and any unexpected full
overflow; do not truncate/remove overflow for PASS. No finance in A.

## B - Exact Artifact And Pre-Call Gates

Use only the existing CPython3.12 native wheel:
`.maturin/q121-16-5/attempt-001/native-wheel-fx-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`.
Saved expected SHA256:
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
Saved extension SHA256:
`b0f31794c6429a271e228acc85beb2cdd852cd4f7b0d212cef07d10192e46c65`.
Build receipt SHA256:
`85e6cddc40f4694b489aea06d5e46f830ffa4b20b9e58dedd42ff6ce74f9ae5c`.
Rust-pin inventory SHA256:
`3da77a6b84b1fad7f7b607096357858b8500089449ce26fcf474401f614ee8bc`.

These are **saved identities, not fresh wheel validation in this review**.
Before accounts: fresh isolated staging, authenticate wheel/RECORD/member/
extension hashes, approved Rust/source drift chain and module origins; perform
one **zero-account handshake** for core1.2.1/native0.4.4/API0.4/ABI0.5 and
required envelope/account/order/algorithm/package/risk/observation capabilities.
Do not reuse a cleaned consumer or modify the main environment. No rebuild.

Every call needs a create-only fsynced intent, attempted-call debit and sealed
input/source/wheel/plan/oracle IDs **before mutation**. Verify fresh remaining
output capacity, at least9,175,040B writer reserve and global disk/RAM floors.
Full success or exposed-partial/error output must publish before assertions;
then verify manifest/COMMIT/all blobs and cold-audit before the next call.
Writer failure must remain incomplete with full custody, not a fabricated
financial rollback, smaller output, retry or lost attempted-call charge.

## Sessions And Expected Economics

At most **seven new terminal sessions**, sequential: six mixed cases and
one explicitly labeled D01N variant. Zero prefix sessions, optimizer runs,
successful-account reruns, controls beyond this roster or automatic retries.
Choosing not to approve D01N reduces the grant to six; it never certifies
the exact G01 tuple. These are synthetic conformance, not venue calibration.

| Case | Required Account/Policy Witness |
|---|---|
| D01N | Native bracket naturally rejects stop94 under lower band100; bounded retries/correction. Entry10 at100: quote1000/base10/NAV2000. Preserve transient/terminal distinctions; not exact G01/P04. |
| D04 | Algorithm6000 + package4000 share the same10000-lot opportunity; quote980000/base10000 counts, NAV100; prove no double-consumed liquidity. |
| D05 | Actual reserve12000 leaves8000 spendable; package request cannot invent funding/reserve/fill. Audit the independent algorithm and incomplete package, not requested quantities. |
| D06 | Existing algorithm1-lot fill survives atomic package failure. Failed workspace creates no package principal/debit or consumption; retain actual rejection reason. |
| D07 | Firm modeled quote matches2 of target5; remainder3. Independent algorithm fill retained; quote999998/firstbase5/secondbase94 counts, NAV100.08. No full-parent completion claim. |
| D08 | Independent extra inventory plus real hedge/cancel/late fill: quote700000 reserved, base1=30000/base2=10000, position=-30000; NAV101, physical residual integral27e-9 BASE-seconds. |
| D09 | Target4 available19 but received23; earlier client decisions unchanged. Conditional intended buy35000/finalposition+10000 and integral49e-9 must be checked against actual clocks/constraints; retain incomplete/residual if contract prevents it, never add liquidity/retune. |

Join task/package/node/order/command/revision/report IDs, received/economic/
available clocks, accepted and actual filled lots, cash/reserve/locked and all
liabilities, position cost basis, source depletion and physical/known/projected
residuals. Integer equality and existing independently justified float tolerances
remain unchanged. Never compute expected figures from the returned summary.

**Exact G01-G03 remain HOLD_EXACT_TUPLE.** G02 has no admitted early stop-only
expiry ingress; G03 has no equivalent received cancel-rejection ingress. Do
not fabricate recorded statuses or count their absence as new failed finance.
D01N requires explicit acceptance as a variant, not substitution for G01.

## Full-Output Admission And Retained Forecast

All six native classes, risk-summary callable, optional getters/masks,
aliases, native and wrapper histories, metadata, exception attributes and
exposed partials remain captured. Source count-algebra uppers across the seven
requests:13orders/27commands/37fills/104reports/165operations/330postings/
742snapshots; these are **bounds, not expected outcomes or measured work**.
Each declared layout has200 array occurrences. Header uppers:
201610/239670/239670/249258/251006/253800/258736B. B must recompute authenticated
fits; a number in this document is not its executable certificate.

**Requested B retained cap32MiB**, allocated bytes including directory/file
rounding, in create-only `g-combined-native-01`; old combined2.25MiB unchanged.
The conservative payload forecast uses the unchanged full4MiB cap per call,
not a hoped-for compression ratio or a dropped field:

| Reservation | Upper Bytes |
|---|---:|
| Seven complete encoded packet payloads,4MiB each | 29360128 |
| Seven full manifest slots,256KiB each | 1835008 |
| Seven intent/COMMIT/failure-sidecar slots,12KiB each | 86016 |
| Seven complete immutable input slots,128KiB each | 917504 |
| Seven full terminal/cold-audit slots,64KiB each | 458752 |
| Shared seal/handshake/work/cleanup/known-error evidence | 524288 |
| Subtotal before allocation-rounding reserve | 33181696 |
| Remaining allocation/failure headroom within32MiB | 372736 |

Before granting B executable readiness, pure publication proofs must show the
input/manifest/sidecar/receipt slots fit **without truncation**, account for
every file and directory block and reserve the stop-on-first-failure branch.
Incomplete proof means HOLD, not authority to launch until the cap is hit.
Arbitrary Python/OS failure is outside the known-error certificate; preserve
any complete unexpected overflow and report the breach, do not delete it for
cleanup PASS. Use bounded complete receipts and reference shared pin tables
instead of duplicating1283 paths per packet.

Whole-phase forecast:
`64757760 existing +131072 new A +33554432 new B =98443264B`, below the unchanged
96MiB/100663296B cap by2220032B. No phase-cap increase is proposed. The old
2.25MiB lane remains immutable at its exact cap. If fresh inventory differs,
HOLD before execution; no bulk cache/evidence deletion to force admission.

## Time, RAM, Disk And Cleanup

**Requested B time ceiling1050s**, not an ETA: entry/pre-call work60s, fresh
staging/identity60s, seven calls/publication at120s each, cold audits60s and
closeout30s. Zero-account handshake is not an eighth financial session.
Carry native577.6772434144054s -> at most1627.6772434144054/2400s. Do not charge
new source/pytest work to this ledger: A has its separate40s source grant.
Every failure/guard/shutdown/cleanup cost stays charged, no ledger reset.

One financial worker/numeric thread, peak owned RSS2GiB; available RAM at entry
at least2.5GiB so the2GiB allowance leaves the512MiB live floor. Scratch128MiB
aggregate (64MiB isolated staging plus64MiB input/publication/worker space),
including at least9,175,040B reserve per call. Keep disk free>=5GiB+512MiB
forecast and free inodes>=10,000; monitor after publication/cold audit.

Only separately registered ignored scratch roots `scratch/g-reason-binding-01`
and `scratch/g-combined-native-01` are disposable after workers exit, host PID/
cwd/FD/maps/runtime-lock checks and source/artifact/evidence hashes reconcile.
Keep all old data, source, private alphas, artifacts, packets, FAILs and current
offline libraries. Retain full console/JUnit/call/partial/output/COMMIT hashes
before scratch removal; report actual free-space delta, not directory-size
sums or additive hard-link savings. No persistent service is stopped.

## Exit And Remaining Scope

A exits only with source-bound/cold/pure/architecture/custody/cleanup PASS.
B exits with every attempted session accounted for and exact packet disposition,
or a retained first failure/HOLD. Neither automatically closes Q121-16.5:
exact protective-failure tuples, broader parent/task/window coverage, strict
observed sequence/receive clocks and empirical cost-model identifiability keep
their explicit dispositions. No observed/profile promotion from synthetic
combined packets. No16.6, download, build, optimizer, CI, push/merge or release.
