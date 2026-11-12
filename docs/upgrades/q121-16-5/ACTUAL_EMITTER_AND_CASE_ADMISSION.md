# Actual Emitter Review And Six-Case Admission

12 November 2026, Asia/Saigon. **PREPARATION_COMPLETE; EXECUTION_HELD.**
[Approved review scope](ACTUAL_OUTPUT_REVIEW_ADMISSION.md),
[metadata/custody facts](actual_output_review_result.json),
[metadata-only cleanup](../../maintenance/Q121_16_5_ACTUAL_OUTPUT_REVIEW_CLEANUP.md)
and [unified phase](../../../upgrade/implement.md#q121-16-5).

## 1. Status And Baseline

Review baseline `9e5a500`, core1.2.1/native0.4.4/API0.4/ABI0.5/FXschema1.
Only preparation documentation and a stdlib metadata verifier are new. No
production, runtime, financial request, mathematical estimator or default changes.
The unrelated owner edit in the unified plan is preserved and excluded from
this change's commit. Historical registrations, results and FAILs stay intact.

Historical exact native wheel SHA256:
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
Its existing build/loaded-origin/FX proofs are reused references, not a new
wheel-open, installation or native test. Source/readiness below is separate
from artifact, observed-profile and calibration qualification.

## 2. Planned Versus Actual

| Work | This review | Not performed |
|---|---|---|
| Actual emitter/getter/error tracing | Static implementation mapping | No live reflection or getters |
| Six-case inventory | Reconcile plain committed metadata and descriptor seals | No source/checkpoint/blob decode |
| Full-output sizing | Separate proven constants from missing case-specific terms | No numeric certificate fabricated |
| Admission | Ordered implementation, read and pilot prerequisites below | No execution grant or new financial result |
| Verification/cleanup | Static metadata, links, arithmetic and custody | No pytest/Cargo/account/build/HTTP |

Detailed normative references are in the approved review scope: guide08-11,
handoff37, atomicity39, report35.2/35.3 and companion6/12. The phase's larger
task/window/fill acceptance remains unchanged.

## 3. Actual Authority And Transport

Public route remains `event_driven(input_mode="orders", profile="audit",
backend="rust", accounting_backend="native_currency_v1")` with the existing
`FinancialExecutionRequestV1`/`FinancialReplayRequest`. Native remains sole
matching, posting, fee, risk, depletion and reservation authority. The research
adapter may choose references/size/commands; its oracle does not execute money.

| Current code | Actual behavior / proof gap |
|---|---|
| `limited165/adapter.py:lower` | `invalidate()` appends a hold sidecar, not an `fx_invalidate` event. Positive FX only is lowered. Installed FX capability alone does not repair this bridge. |
| `limited165/request.py:typed` | Rejects any HELD descriptor before construction. Keeps missing opening base FX, audit retention and no observation history. Do not bypass the guard or relabel an old seal. |
| `limited165/capacity.py:bound` | Heuristic event/timestamp estimate, not a derivation of all generated actions, shifted feedback, error or output cardinalities. Must be re-derived after invalidation lowering. |
| `limited165/output_bound.py:guard_output_bound` | Every actual-source declaration deliberately HOLDs; only the closed synthetic codec has trusted evidence. |
| `limited165/packets.py:admit_output_bound` | Always returns actual-source uncertified/HOLD, even if caller totals fit. Must not be changed to trust caller integers. |
| `limited165/packets.py:_capture/_encode/write_packet` | Reflects `dir()` getters, calls `risk_summary`, duplicates array occurrences; checks output size after capture/encoding. Intent/failure record is not a complete result certificate. |
| `fxnative165/capture.py:encode/invoke` | Separate synthetic qualification JSON serializer, arrays become lists; not the limited-pilot NPZ codec or its pre-mutation bound. Do not register it by resemblance. |
| Native financial replay/order adapter | May attach `quantbt_financial_partial`, failed/uncertain operation after committed work. Earlier fills cannot be rolled back or rerun for cleaner output. |

No positive public financial checkpoint/fork/reset or private scheduler/emission
map claim is added. Full public output is not a full internal scheduler trace.

Specific static findings (not newly executed failures):

- `financial_output.rs:379` exposes signed `reservation_metadata` and canonical
  unsigned `reservation_metadata_u64`; signed getter rejects IDs above i64.
  A reflective capture then correctly becomes incomplete, not silently complete.
  Prove the six-case ID domain fits both, or register a versioned alias/error
  representation; do not discard the legacy getter from a claimed full roster.
- `fxnative165/capture.py:encode` omits callable `risk_summary()` and its error
  record does not retain operation markers/args/traceback. Publication after
  return lies outside the financial call's try block. This serializer proves
  its targeted assertions, not complete public-result/error custody. Existing
  PASS witnesses are not retroactively full-output certificates.
- Native product risk flattens two values per row-validity flag. Current
  `FieldBound` mask shape/count equality cannot express that nonempty flattened
  layout directly. Use explicit row/column mask semantics or a versioned,
  lossless reshape/view declaration; no changing engine values or masks.
- With history requested, native observation getters and adapted wrapper
  buffers/header both get captured; count both occurrences unless an explicit
  lossless reference codec proves otherwise. Here both remain absent by request.
- Audit/score optional detail can be null rather than an empty array. Neither
  representation may be substituted by a convenience default in the oracle.
- Replay may attach partial plus failed/uncertain operation; feedback partial
  attachment and carry adaptation can themselves fail. Known native errors
  do not establish a bound for arbitrary callback/getter/writer exceptions.

## 4. Full-Output Inventory And Known Limits

The certificate must enumerate the **actual emitted getter paths**, including
empty optional families, aliases, scalar/string fields, masks and provenance;
not just the fields consumed by the money oracle. Required families:

| Family | Required bound / closure |
|---|---|
| Account | Balance buckets, positions/basis, journal/posting IDs/counts, fees, NAV/collateral validity/issues and operation counters |
| Carry/product/risk | Trace IDs/metadata, outstanding obligations, FX validity, product lifecycle/scenarios, risk tables and `risk_summary`; absent components explicit, not skipped |
| Orders | Commands, orders, reports/delivery, fills/corrections, reservations, rejection/status and definition histories |
| Liquidity | Every retained `(symbol,side,price)` row including zero/tombstone/stale/inaccessible rows, masks, counters and model metadata |
| Algorithms/packages | Optional child getter families; these six cases have no parent/package bundle, so prove null/empty schemas rather than deleting getter paths |
| History | Explicit null because no observation plan requested; no enabling snapshots to repair bounds or inventing NAV history |
| Wrapper/sidecars | Public metadata, schema names, lineage, closed-group/age/invalidation dependencies and all24 slot dispositions |
| Failure | Known native partial/error shape, getter failures and failure custody; arbitrary Python `args`/attributes/traceback have no universal finite4MiB proof |

**Current constants, not a complete certificate:** packet4,194,304B,
header262,144B, arrays256, reserve9,175,040B (`2*packet+3*header`). Depth
layout66B/row; generic retained maximum65,536 gives4,325,376B in depth arrays
alone, before other fields/framing. This shows the generic maximum cannot
certify fit; it does **not** measure W0/W1 as oversized. Accessible400/side
is not a retained-row bound. Snapshots do not erase retained tombstones.

Depth staging62operations implies61nonzero fills plus one release fit the
declared arithmetic, while62plus release do not. Actual source sweep bounds,
fee operations, preflight and partial custody still require direct proof.
Do not truncate depth, size or requested audit fields to pass.

The closed synthetic codec uses NPY1/ZIP-STORE/compact ASCII/identity blobs.
The actual packet uses NumPy compressed NPZ, pretty JSON and gzip blobs.
Synthetic overhead cannot certify the actual writer. Derive numeric arrays,
expanded NPY/header/ZIP framing, JSON escaping/aliases, compressed worst-case
overhead, manifest, error and emergency reserve separately. No favorable
compression ratio or small observed packet is a worst-case proof.

**All six actual output byte bounds remain `UNKNOWN_HOLD`.** Runtime size
checks prevent a successful oversized packet claim but run too late to be
pre-mutation admission. Unexpected capture failure is incomplete custody,
not complete output or account rollback.

## 5. Six Cases And Source Rights

One retained date, OKX ETH-USDT spot,4November2026UTC. W0 `[00:00,00:03)`
has10,629book rows; W1 `[12:00,12:03)` has11,387. Plain historical metadata
records these counts; no payload was recounted in this review.

| Case | Registered / prepared / blocked slots | Historical invalidation holds | Current admission |
|---|---|---:|---|
| W0-BASE |4 /3 /1; slot2 stale/unconfirmed |109|HELD bridge + full output/source joins |
| W0-COMPETE |4 /4 /0 |109|HELD bridge + shared-consumption/full output |
| W0-GAP |4 /0 /4; quarantine all |21|HELD; proposed negative no-command scenario |
| W1-BASE |4 /2 /2; slots2/4 stale/unconfirmed |191|HELD bridge + full output/source joins |
| W1-COMPETE |4 /2 /2; slots1/2 stale/unconfirmed |191|HELD bridge + shared-consumption/full output |
| W1-GAP |4 /0 /4; quarantine all |24|HELD; proposed negative no-command scenario |

Totals11prepared/13blocked of24slots, **not11accepted orders or fills**.
Holds are repeated historical sidecar observations, not unique native events;
do not allocate one event per hold without causal/idempotency reconciliation.
Every case is NOT_RUN. K01/K02 retain their old request hashes/status; a sealed
request is not a native executed control. This review does not execute them.

W0 unavailable first3ms; W1 bootstrap retains unknown individual ages, not
fresh injected depth. Keep per-price250ms/global250ms freshness, interval500ms,
closed source timestamp groups,1ms submit/feedback and source row order.
Group/FX and commands at the same timestamp must respect scheduler phases.
GAP at+500ms quarantines matching to the end, not reset/refill. All slots occur
after GAP, hence no command/fill support should be manufactured for those cases.
Cash-only account may retain valid NAV without base FX; held inventory may not.

Strict observed continuity remains unqualified: no venue sequence/receive
clock, historical rules or cross-stream tie frontier; original HTTP framing
is incomplete. Public trades remain display-only. Proposed native fidelity is
`synthetic`, with separate real-public-source/model provenance. Six scenarios
on two windows/one date do not satisfy six disjoint windows on>=3dates, nor
100tasks/30fills per algorithm. No queue/impact/latency calibration follows.

## 6. Next Implementation Admission Proposal

**NOT YET APPROVED.** One cohesive source/pure preparation package, no new
endpoint or account engine; prefer no Rust change unless review proves a
required getter/error witness is genuinely unavailable. If Rust is required,
stop and present that extension/build admission before implementing it.

| Step | Work | Gate before proceeding |
|---|---|---|
| I01 | Lower genuine invalidation causes with monotonic source/revision IDs and closed-group dependencies; generate newly identified descriptors, keep old ones | Prefix/future mutation, retry/no-resurrection, stale/gap/zero-balance and same-timestamp tests; no new commands at blocked slots |
| I02 | Versioned, artifact-bound actual getter/alias schema and lossless codec/error adapter; derive every count/byte term and enforce before native call | Unknown/new getter, missing/mismatched mask, forged caller totals/artifact/schema, over-cap and no-history cases must HOLD/reject before mutation |
| I03 | Independent source-fill joins using committed fill IDs/clocks and source prefix plus native consumption; keep ordered monetary oracle | No fill beyond price/depth/freshness/lot limits; principal/base/fee conservation; independent cases reset, same-session pairs share depletion |
| I04 | Full writer/cold roundtrip for success and known committed partial/error, immutable arrays and create-only custody | Error partial captured as typed native data, not unsupported exception attributes; no duplicate application, truncation or rerun |

Planned test obligations (not executed here): complete getter enumeration and
aliases/empty optionals; masks/null NAV;61/62staging; exact-cap/+1NPY/NPZ/JSON
and array256/257; incompressible/escaped text; unknown getter/exception;
artifact/descriptor substitution; source-prefix and future mutation; gap with
cash-only versus held inventory; concurrent pair depletion; fee/posting
corruption; callable-risk inclusion, high-ID signed-alias rejection, row masks,
duplicate history, null-versus-empty detail, failed/uncertain operation markers;
after-commit and post-return encoder/publication failure with no account replay. Reuse old tests
only where source, artifact, codec and assertion identity remain applicable.

Proposed source/pure allowance:1worker/thread, RSS<=2GiB, <=300s/command,
<=600s total including failures/static/cleanup, scratch<=64MiB, new retained
<=4MiB within phase96MiB, disk>=5GiB+512MiB and RAMavailable>=512MiB.
No tests/build/read/restore/native/HTTP authority is activated by writing this
proposal. A failure stops; no automatic repair/retry or old budget reset.

## 7. Separately Approved Derived-Checkpoint Admission

**NOT AUTHORIZED BY THIS REVIEW.** Read/decompress each saved parsed-row
checkpoint once, not six lowerings or the raw/normalized archives. Existing
manifest references bind W0 raw5,875,250B and W1 raw6,492,658B, total12,367,908B
(encoded399,111+434,062B). Preserve exact hashes, identity and lineage, verify
EOF/CRC and expose cause/key/density/arrival-depth evidence in one traversal.
Also validate the frozen bootstrap sidecar when needed; never relabel unknown
age as fresh. Do not open those payloads just to estimate runtime now.

Proposed separate read amendment: at most2checkpoint intents,16MiB aggregate
expanded reservation, one worker, RSS<=512MiB, <=120s total including failures,
scratch<=64MiB, compact new metadata<=2MiB within phase96MiB. Preserve the old
556.990146s read cost; the proposed new allowance is explicit, not a reset of
the old600s command grant. Reserve16MiB against the old decompression ceiling
before opening:1,823,722,057B total upper debit; if both exact checkpoints
complete, charge12,367,908B to reach1,819,312,749B. Failure retains full reserved
debit and stops; no automatic reread. No native/account execution at this gate.

Export actual maximum retained keys including tombstones, row/timestamp groups,
shifted scheduler fanout, invalidation dependency identities, per-arrival price
eligibility and fill-depth upper bounds. A reference scanner is not a second
financial matcher. If any output term remains unknown/over-cap, keep that case
held and report its first missing term before any pilot.

## 8. Future Native Pilot Gate, Not Launch Authority

After I01-I04, checkpoint and certificate gates PASS, present a fresh execution
manifest bound to exact wheel/source/codec/descriptor hashes. No rebuild is
presumed necessary merely because research tools change. Fresh staging,
RECORD/loaded-origin/capability and native-denied collect gates remain required.
Any reused K01/K02 financial witnesses need exact source/artifact/assertion
identity; none currently becomes executed by its request seal.

At most2synthetic controls then6source scenarios, each separately intent-sealed
and packet-audited before the next; count failures, keep prior45bounded FX
controls separate, never reset or mix their ledger with source pilots. Proposed
pilot worker/thread1, RSS<=2GiB,120s/account, <=2,400s including staging/cold/
failures/cleanup; not a measured ETA. Full per-packet limits stay unchanged.
Reserve at least9,175,040B before each account and budget retained failure
custody as well as successful packets. For8maximum packets, raw packet/header
framing plus metadata may need about40MiB in a **new proposed** lane; final
case-specific certificates and phase96MiB headroom must admit the total first.
Do not move evidence between lanes to evade the old16MiB preparation cap.
Original all-preparation/pilot costs remain separately visible, not free retries.

Cleanup inventory must be sealed with that later executable manifest; proposed
only new exact scratch roots for stage/input/run, never old lanes, caches,
data or environments. Host PID/cwd/FD/maps/lock checks and protected hashes
precede any deletion. A cleaned consumer must be freshly staged for reuse.

## 9. Interpretation, Compatibility And Remaining Debt

No economics measured; three-minute controls cannot prove alpha edge, Sharpe,
decay or live queue/impact. Current review exposes an **integration gap** in
source invalidation and an **admission/codec proof gap**, not a newly reproduced
financial arithmetic defect. Native remains authoritative; no margin/fee/
funding/clock policy change, new public endpoint or installed-PyPI claim.

Unknown complete output/error schemas and independent source joins are real
in-scope obligations, not merely stale documentation. Broader source coverage,
algorithm/parent/package support and empirical identifiability remain separate
phase obligations. No current full-guide/whole-phase PASS,16.6 or release.

## 10. Verification, Cleanup And Artifact Index

`tools/q121_runtime/actual_output165_review.py` performs stdlib metadata/static
reconciliation only. Its immutable lane stores source/metadata hashes and
historical file stat identities; it never imports QuantBT/NumPy/native or
opens encoded market/checkpoint/output/artifact bytes. Reported runtime tests
are NOT_RUN. Prior80pure/2,816combined-regression/architecturePASS remain the
old source-bound witness chain, not rerun or enlarged by this review.

The linked JSON records per-case facts, provenance, byte arithmetic, actual
metadata cost/resources, changed-file scope and cleanup status. No scratch or
consumer is created; no deletion/reclaimed-space or host-wide inactivity claim.
Rollback is discard this unactivated admission, not alter historical evidence.
Next approval requested is I01-I04 source/pure work; checkpoint reading and
native pilot execution remain separately gated.
