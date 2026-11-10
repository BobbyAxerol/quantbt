# Stage 3 Native Pilot Checkpoint

Historical checkpoint. For the 10 November approved Mapping recovery and new
shared behavior stop, see [the successor report](STAGE3_COLD_RECOVERY_REPORT.md).
The original failures described below remain immutable.

Date: 9 November 2026, UTC. Phase: **Q121-16.4, still open**.
Disposition: **STOP_COLD_CALENDAR_MAPPING_CONTRACT / ONE_SESSION_RETAINED**.

The [approved admission](STAGE3_NATIVE_ADMISSION.md) allows preparation then
at most eight calendar/shared-account pilots, with an immediate stop on a
new financial, output or accounting failure. One session was spent exactly
once. Its full packet was saved before cold reconciliation failed; the other
seven cases are **NOT_RUN**, not skipped passes. No account retry occurred.

## Scope And Custody

The four full request/spec/policy seals remain those from
[Stage 3 pure qualification](STAGE3_PURE_REPORT.md). Calendar is **pre-expiry**
only, on the actual September/December ETH-USDC contract identities. Shared
portfolio retains one physical account, initial inventory/debt, fixed policy
priority and finite reservations. Prices are retained public inputs; fees,
capacity, risk and availability retain their declared modeled assumptions.

No core/Rust, recipe, sizing, account, source clock, fee, objective or tolerance
was changed. Exact artifact identities remain:

- Candidate SHA-256: `508b37af930f3d3c9846ddc2cfa057f1ecf063474227b7aa5891da9ae12f1c03`.
- Wheel SHA-256: `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
- Extension SHA-256: `427c91c3a3f3f1752a88495ec35171212e0091a5da2d8e5320ff93929edd38fb`.

The exact wheel was restored, not rebuilt or installed over site-packages.
Cleanup subsequently removed that disposable extraction; reuse requires a
fresh verified restoration. Original data/artifacts and all receipts remain.

## Preparation And Work Ledger

Evidence root: `.maturin/q121-16-4/attempt-001/stage3-native/`.

| Step | Result | Meaning |
|---|---|---|
| `commands/tests-01` | FAIL_RETAINED: 481 passed, 1 failed | A deliberate-corruption test tried to write its read-only fixture. Zero native sessions. |
| `commands/tests-02` | **482 passed**, zero errors/skips | Only that test-owned corruption setup was corrected. Current-source pure suite, not actual native accounting acceptance. |
| `commands/preflight-01` | PASS | Four complete original seals, source/artifact custody and full output forecast. |
| `commands/restore-01` | PASS | Exact qualified wheel members restored. |
| `commands/calendar-base-family` | **FAIL_RETAINED** | One native account completed and was persisted; cold oracle then failed on immutable mapping access. Queue stopped. |
| `readback-diagnosis-01` | FAIL_RETAINED, zero sessions | Standalone cold diagnosis initially resolved installed core rather than source; missing-module error, charged conservatively at 10 seconds. |
| `readback-diagnosis-02` | DIAGNOSED_NOT_QUALIFIED, zero sessions/imports | Correct source import reproduces the saved-packet error and retains traceback. No source, packet or original receipt change. |
| `cleanup-01` | Operational PASS only | Host-checked removal of the two registered inactive scratch roots. |
| `metadata-01` | FAIL_RETAINED, zero sessions | Final metadata harness enumerated its own newly created, unfinished receipt directory; retained with a separate conservative 10-second charge. The successor must enumerate prior costs before creating its output. |

The final test count is **482 distinct current-source tests**, not a sum of
reruns. Source-pin manifest SHA-256 at tests/preflight/restore/finance is
`b8c0ca9b5b0a9b9a29c9706e845e749cc9e227fb6cd5695335dc435b0185137c`.

Forecast for eight cases was 32,781,632 bytes, below the 32 MiB increment;
conditional observation history alone accounted for 23,868,736 bytes. This
forecast is not a certificate for the seven outputs never generated.

New focused tools cover received-policy recording/replay, actual-command joins,
calendar exact-count basis/PnL arithmetic, shared initial-debt/APR arithmetic,
create-only session guards and a lossless native sidecar. The sidecar retains
product, position-posting, account-NAV and unsigned-reservation buffers missing
from the historical packet shape; old packets and writers are not rewritten.
Those preparation tests do not replace the failing actual end-to-end oracle.

## Exact Failure And Test Gap

The cold reader correctly reconstructs `FinancialObservationHistory`, whose
`buffers` property is an immutable `mappingproxy`. Calendar `_history()` passes
that mapping to `_rows()`. `_rows()` accepts indexing only for `dict` and
otherwise uses attribute access, causing:

```text
stage3164_calendar_actual.audit -> _history -> _rows
AttributeError: 'mappingproxy' object has no attribute 'clocks'
```

This is a **research cold-consumer contract defect**, not evidence of a native
accounting error. It occurs after the preceding oracle checks but before the
complete observation/NAV audit, received-policy audit, command audit and
behavior gate finish. Therefore accounting, policy and facade parity are
**NOT_CERTIFIED**, not PASS. The literal oracle fixtures used mutable mappings;
the packet roundtrip tests did not pass the reconstructed immutable history
through the complete calendar oracle. That missing integrated test must be
added before continuation.

The appropriate narrow correction is to accept the declared read-only Mapping
contract (or make an explicit non-mutating mapping view at the consumer
boundary), retaining all dtype/shape/mask/count/clock/source checks. It must not
make arrays writable, change native code, waive valuation issues or infer
missing values. This correction and continuation need separate owner approval
under the original stop rule; neither has been performed in this checkpoint.

## Saved Output, Not Yet Independently Qualified

The following are raw packet values, **not a reconciled economics result**:

| Calendar / base / family field | Saved value |
|---|---:|
| Original fills | 4 |
| Terminal near/far position lots | 0 / 0 |
| Terminal NAV | 19,987.10416040 USDC |
| Fee counts, currency quantum 1e-8 | 79,935,660; 80,518,200; 85,282,260; 86,247,840 |
| Total native reported fees | 3.31983960 USDC |
| NAV snapshots | 58 |
| Valid / invalid snapshots | 57 / 1 |

The invalid snapshot is retained with its mask/issues; no zero fill or stale
NAV substitution occurred. Its independent semantic reconciliation remains
unfinished. A completed `simulate` call took 0.013109 seconds on this small
case; the guarded command took 6.589870 seconds. Neither is a benchmark claim.

Remaining cases: calendar base/generic; calendar adverse/family and generic;
shared base/family and generic; shared adverse/family and generic. No shared
native acceptance or family/generic comparison can be inferred from this run.

## Resource And Exit Disposition

[Cleanup receipt summary](../../maintenance/Q121_16_4_STAGE3_NATIVE_CLEANUP.md)
records 169 host PIDs, 7,934 protected files and zero busy/hash mismatches.
Only registered test fixtures and exact-wheel extraction were removed.
Observed free bytes increased by 27,574,272; terminal scratch is zero and
retained evidence is 93,552,640 bytes, below 128 MiB. Peak owned RSS during
the guarded commands was 240,947,200 bytes, below 2 GiB. Later documentation
and metadata are recorded separately and do not replace this operational receipt.

Aggregate charged time through cleanup is 61.002438 seconds / 1,200, including
the original 5-second diagnosis charge, all guarded commands, the separate
10-second cold-import failure charge and the 5.148376-second cold readback.
Final metadata cost is additive. No budget or session counter is reset.

**Exit:** preparation and operational cleanup pass their bounded scope;
actual Stage 3 certification is **OPEN / STOPPED**, with all failures retained.
Suggested next grant: narrow cold Mapping fix plus immutable-history regression,
reconcile this original packet without rerunning its account, then only if all
accounting/writer/policy gates pass, run the seven unspent cases under the same
eight-session and resource ceilings. Any new financial failure must stop again.

Q121-16.4 broader source/lifecycle/activity blockers remain; there is no
through-expiry, three-cycle, observed-liquidity or economic-edge claim.
No build, HTTP, optimizer, service action, push, CI, release or Q121-16.5 occurred.
