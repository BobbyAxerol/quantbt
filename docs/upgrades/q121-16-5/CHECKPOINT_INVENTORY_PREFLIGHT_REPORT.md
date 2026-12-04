# W0/W1 Inventory Admission Preparation Result

12 November 2026, Asia/Saigon. **SEAL_FAIL_RETAINED / PURE_NOT_RUN.**
[Registration](CHECKPOINT_INVENTORY_PREFLIGHT_REGISTRATION.md),
[machine facts](checkpoint_inventory_preflight_result.json),
[metadata-only cleanup](../../maintenance/Q121_16_5_CHECKPOINT_INVENTORY_PREFLIGHT_CLEANUP.md)
and [phase](../../../upgrade/implement.md#q121-16-5).
The approved preparation task is not complete; no admission was sealed.

## Planned And Actual

Written but unqualified: immutable metadata-only checkpoint plans, strict
W0/W1/window/ref/bootstrap/debit preflight, plain-journal/hash-chain adapter,
stat-only payload binding, closed pure context and synthetic tests. Unknown
keys/tombstones/causes/arrival-depth/fanout/actual-output terms stay UNKNOWN.
There is no actual checkpoint decoder, scanner, native runner or account call.

One delegate authored only synthetic admission tests, without executing them;
write ownership is closed. Parent authored metadata/path tests and integration.
No src/quantbt, Rust, account economics, matching, fee, clock, endpoint, roster,
publisher, source data/reference or default change.

Actual seal command failed before entry/lane/scratch creation, at
checkpoint165_metadata.prepare: **KeyError('evidence_pins')**. The normalized
receipt has schema quantbt.q121165.normalized_read_execution_result.v1 and
uses **delta_pins** for journal hashes. The new adapter assumed a different
name. This is our metadata-mapping error, not corrupt data or an engine bug.
The command had authenticated predecessor/source scope and read only the two
allowlisted, hash-verified plain docs JSON files before this failure. It had
not opened the historical journal or performed payload stat binding yet.

| Gate | Actual disposition |
|---|---|
| Admission/reference seal |FAIL_RETAINED, no entry/admission produced |
| Collection / new pure tests |NOT_RUN |
| Prior375-case regression rerun |NOT_RUN, historical375/16subtestsPASS retained |
| Architecture for this source |NOT_RUN |
| Actual checkpoint/bootstrap opens, hashes or decode |0 |
| Native/account/build/network |0 |
| Metadata custody / no-scratch cleanup |PASS within reported scope |

No source or test changes or retries followed the failure. The original tool
stderr is retained as an explicitly copied tool-output transcript, not claimed
to have been redirected to a log at launch. The intended retained lane now
holds failure custody only; it is not a successfully sealed/tested lane.

## Costs, Resources And Custody

Baselineea3bfa9. Carry119.98422097484581s; the failed seal observed command wall
was0.222641477s. Conservatively reserve30s cleanup/static/metadata:
**150.2068624518458/600s upper debit**, not elapsed benchmark time.
The field-mapping error occurs before a durable entry; source pins are captured
after failure for future custody, not retroactively called a pre-run seal.

Only exact registered retained failure metadata is created. The disposable
scratch root never existed; no deletion, host-wide inactivity, reclaimed-space
or artifact freshness claim. Current source hashes and old plain evidence are
checked; old payload custody is stat-only. Source/Git, both historical FAILs,
all PASS/log/JUnit/receipts, artifacts, data, environments/caches/services remain.
The facts record current resources, source count and old file reconciliation.

## Remaining Scope And Next Approval

W0/W1 reference sizes are historical metadata, not newly inspected payloads:
5,875,250 +6,492,658 =12,367,908expanded bytes. No16MiB reservation, new read
intent, actual-source inventory or output certificate was activated.
Old read556.990146s/decompression1,806,944,841B, native45/64 and broad historical
account count NOT_INSTRUMENTED remain unchanged. Six actual cases/outputHELD,
Q121-16.5OPEN; no16.6/CI/push/release.

[Narrow metadata-schema successor](CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_PROPOSAL.md)
requires approval: use the actual versioned delta_pins field, add its synthetic
fixture/negative tests, then new seal/pure/architecture/cleanup. No payload
decode or native permission is added. Do not weaken authentication or fix the
failed source in place to turn this receipt intoPASS.
