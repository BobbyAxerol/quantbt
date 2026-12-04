# Carry Request Restore And Exact Cold Measurement Source

16 November2026UTC. Research-only followup worktree, not canonical financial
source/package promotion. [Admission](CARRY_EXACT_MEASUREMENT_RECOVERY_ADMISSION.md).

## Contracts And Results

`restore_request(raw, *, expected_request_identity, max_bytes=12MiB)` restores
only FinancialReplayRequest or FinancialExecutionRequestV1. Record layouts
come from the existing transport's finite component registry plus the explicit
envelope/handshake. JSON never chooses an import/class. It requires complete
fields including generated schema versions, exact primitives/tuple/union layout,
finite floats, strict JSON keys, bounded bytes/nodes/depth, native component
validation, canonical byte equality and original request identity equality.
Integer values accepted by float-typed source fields remain integers; no cast
silently changes the financial request hash. It is not a public decoder or an
account/strategy/model/session checkpoint facility.

`measure_cold_packet(native, metadata, declared_history, declared_score,
request, *, publish=None)` accepts an authenticated cold namespace, not a
forged live FinancialWfoResultV1. It uses the existing cold native-history
adapter and score_financial_wfo API, comparing the complete adapted history and
fresh score declarations byte-for-byte through the existing codec. This checks
source identity, daily/physical NAV, returns, statuses/reasons, fill count and
every reporting field. The optional publisher retains a fresh score before the
cached-score assertion. Missing input/market provenance is still not authorized.

| Source invocation | Result | Elapsed seconds |
|---|---:|---:|
| Initial authored measurement assembly |13PASS |1.479926173 |
| Measurement with publish-before-assert controls |15PASS |1.399429931 |
| Combined source assembly, before constructor recovery |26PASS/6FAIL |1.806065368 |
| Request-only successor, measurement source unchanged |17PASS |1.117388612 |

Current32distinct nodes comprise15measurement and17request controls;77test
invocations total, not77distinct tests. Measurement checks hand-computed first/
flat-day returns, undefined variance, full non-score history fields, cached
identity/source/fill/reason mutations, invalid clocks, publication failure and
saved fresh score on mismatch. Request checks both roots, nested tuples and
optional records, preserved numeric type, duplicate/unknown/missing/schema/
bool-int/width/nonfinite/type-instruction inputs, byte limits, canonical bytes
and mismatched original identity. Node/depth ceilings are implemented; no claim
that this focused suite exhausts all supported financial component combinations.

All qualified source workers have zero native/execution/runtime-IO denials and
no original data reads. Maximum measured source child RSS89,751,552B. JUnit,
entry hashes and receipts are retained in carry-exact-measure-source-01..04.
The13-node preimages and failed constructor-source preimages match their sealed
SHA256. The [narrow recovery](CARRY_REQUEST_RESTORE_KEYWORD_SUCCESSOR.md) changes
only keyword-only envelope calls, not component validation or production.

The delegated decoder task was closed while still running without a source or
test handoff; no output from it was adopted. Main implemented the bounded helper.
Its entire120scommand allowance is conservatively charged separately, not a
measured execution claim. Main retains source/data/custody command costs and
owns the original-request/native pilots and final cleanup. No source tests are
substituted for those actual cold integration witnesses. No finance, optimizer,
native build, network, CI or release is authorized by this source report.
