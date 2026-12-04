# Q121-16.5 Cold And Catalog Admission

11 November 2026, Asia/Saigon.
**OWNER_APPROVED / SOURCE_AND_COMMAND_SEAL_BEFORE_EXECUTION**.

## Authority And Preserved Contracts

The owner approved implementation/sealing of24cold/preflight cases, an import
gate before their execution, and a public metadata catalog probe. Base commit
`6968496`; branch `feat/v1.2.1-economics-apf`. Preserve the owner's unrelated
plan hunk and every historical preparation/16.4receipt. The previous
[contract](CONTRACT_AND_ADMISSION.md) and five manifests remain historical
preparation inputs; this is their additive execution admission, not a rewrite.

Read [phase16.5](../../../upgrade/implement.md#q121-16-5), guide
[08-11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[37-43](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-handoff),
[data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md)
and [cleanup](../../BUILD_TEST_CLEANUP.md). No production accounting, policy,
Python/Rust API, fee/risk predicate, estimator or native wheel change.

Keep Fill/Trigger OCO distinct. Spot protection with nonzero base fees stays
guarded; a successful rejection is not execution support or a final scope waiver.
Disjoint algorithm/package construction does not support nested legs. No silent
retry/market escalation, premature commitment release or financial mutation.

## Actual Source And Cold Test Roster

Dedicated `tests/liquidity_q121165/cold_fixtures.py` builds actual typed cold
records, never imports old public financial test helpers. The24singleton test
functions in `test_cold_preflight.py` match the immutable case IDs/inputs/
expected assertions in [the original plan](test_execution_plan.json).

- O01-O08: fill/trigger OCO choice, invalid source/activation, explicit time and
  action bounds, split-TP command capacity.
- F01-F08: maker/taker/base-minimum guards, quote-fee positive control, effective
  definition and scheduled-fee coverage, explicit zero-base-fee control.
- P01-P08: disjoint/overlapping namespaces, symbol binding, setup-time guards
  for packages/quotes/risk facts, rejection of an algorithm as a trade command.

P07 is a structural risk-frame input with unavailable FX, not a valid evaluated
account or a risk valuation. Definition/schedule fixtures do not prove execution
of their later economic effects. Guards assert the specific exception/reason,
not merely that any exception happened.

Eight separate harness-only tests verify denied native names, catalog allowlist,
archive rejection, Content-Length, redirects, oversized/partial body handling
and durable failed-request reservation. They are not extra domain cases, live
HTTP calls or financial pilots. Both groups share the600s cold budget.

The fresh worker installs native-import/audit and financial-call guards before
ordinary core imports or pytest. It does not fake `quantbt.core`, patch an
installed package or mask native presence. Only source core constructors are
permitted; Python dependencies may import, but no simulation/kernel call,
QuantBT-native import, financial request, endpoint construction, socket/DNS or
subprocess is permitted in a cold worker. Core module origins are recorded.
Transitive import of Python endpoint class definitions is recorded separately,
not blocked or described as an instantiated endpoint. Dataclass constructors
are identified by the actual `self` type/module, not rewritten function names.

Automatic pytest plugin loading and bytecode/cache output are disabled or
redirected to registered scratch. Exact24/8node collection is compared with the
sealed roster; skips/deselections or unexpected nodes do not become PASS.
Before launch, filesystem inventory independent of Git ignores rejects project
binaries, sourceless bytecode and unpinned ignored source. Child project imports
use verified source bytes, never existing pyc; pytest uses plain assertions.
A fresh pycache lookup prefix plus bytecode-write disabling avoids reading or
deleting shared source caches. Cold success requires all three passing phases
for every case, not a collection-only exit code.

## Frozen Catalog Objects And Claims

[Catalog plan](catalog_probe_plan.json) fixes12candidate URLs in order before
HTTP: Binance official README/index, three spot-category listings, three
ETHUSDT date listings, OKX history/docs/changelog/current spot identity.
Declared maximum bodies total1,638,400bytes; each is<=512KiB, aggregate cap4MiB.
Only GET/public HTTPS, certificate verification, identity encoding, no keys,
credentials, Range, WebSockets, trading API or archive bodies. Never execute
downloaded code, follow object keys, assets, continuation tokens or signed URLs.

S3 requests are conditional on the official Binance index body containing the
exact registered catalog-host reference. Otherwise retain SKIPPED_UNVERIFIED,
not an unauthorized alternate-host request. Date prefixes are prospective
metadata queries, not assertions that data exists. Six180-second cells remain
2026-11-04/05/06 at00:00 and12:00UTC; catalog results cannot alter them.

Reserve each request and cap durably before DNS; failed/partial/redirect requests
consume their slot, with no automatic retry or redirect follow. Do not fetch a
response declared larger than its cap or identified as an archive/binary body.
Unknown-length bodies stop at cap and are incomplete unless EOF is observed.
All bytes read, including partial/error bodies, count. Request records retain
actual status, hashes, time and safe error type, never credential/environment text.

The full-doc request is not narrowed by an anchor. Missing/blocked/truncated
documentation is unresolved, not proof of data absence. Current instrument rules
cannot be backdated. A trade archive listing is not a bootstrapped, continuous,
clock-qualified L2 slice; no new window is admitted by this probe. Public L2
without independent own-fill/ack targets still cannot calibrate queue, impact
or actual command latency.

## Resources, Commands And Output Ownership

One serial worker/numeric thread; RSS<=512MiB including supervisor/descendants.
Cold commands<=120s each and<=600s cumulative, including failures/import/harness.
Catalog has a separate hard300s command cap,20s request timeout and280s internal
deadline leaving a receipt tail. Maximum12attempts/4MiB actual bodies/512KiB per
body. No retry budget reset. Resource guards keep RAMavailable>=512MiB,
free inodes>=10,000and disk>=5GiB+64MiB forecast. Fresh checkpoint before source
work:12,880,732,160free bytes,6,205,349free inodes,6,596,263,936available RAM bytes.

New retained evidence/docs<=8MiB; registered scratch<=32MiB. Retained lane:
`.maturin/q121-16-5/attempt-001/cold-catalog-01/`.
Only cleanup root: `.maturin/q121-16-5/attempt-001/scratch/cold-catalog-01/`.
No environments, JIT/native builds, native staging, market archive acquisition,
optimizer, account, callback or financial replay is allowed.

Entry pins source, exact24selectors, prior source/history/intents and all current
admission/test/catalog inputs. Each command intent/log/receipt is create-only.
Commands use existing runtime-owner lock, source/resource checks and measured
owned RSS, not a presumed idle host. Modes are exactly:

```text
python -B -m tools.q121_runtime.cold165.control seal
python -B -m tools.q121_runtime.cold165.control imports
python -B -m tools.q121_runtime.cold165.control harness
python -B -m tools.q121_runtime.cold165.control tests
python -B -m tools.q121_runtime.cold165.control catalog
```

Use the existing `/root/bobby/pool_alpha/.venv/bin/python`, no dependency install.
Import PASS precedes test collection/execution; harness and24cold PASS precede
HTTP. Source/roster/writer defects stop the lane and preserve the first failure;
source-changing recovery requires a separately sealed successor, no overwrites.

## Exit And Cleanup

Expected output: exact-case JUnit/results, actual core origins and no-native/
financial/IO guard summary, bounded catalog intent/body/hash/status ledger,
source/history readback, resource/cleanup and clear capability dispositions.
Report24domain ingress tests separately from8harness tests; neither is a native
fill, accounting, observed-window or empirical calibration certificate.

After commands/delegates stop, host-visible PID/FD/maps checks must pass before
removing only the registered inactive scratch. Review internal pytest links;
preserve exact bodies, packets/FAILs/logs/JUnit, source/data/wheels and offline
dependencies. Verify all protected hashes and actual free-space change afterward.
No source edits while sealed commands/cleanup run. Final source/docs are committed
locally; no16.6, CI, push, merge, tag or release. Further acquisition/build/pilot
requires its own concrete source/profile/request/output/time admission.
