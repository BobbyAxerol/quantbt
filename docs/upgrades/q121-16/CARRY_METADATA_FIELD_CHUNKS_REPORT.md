# Carry Metadata - Field Partition And Independent Declaration

16November2026UTC. **PARTIAL: SOURCE/DECLARATION PASS, PUBLICATION TIME FAIL**.
Within the [registered scope](CARRY_METADATA_FIELD_CHUNKS_ADMISSION.md),
[16.7](../../../upgrade/implement.md#q121-16-7) and
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).
[Machine index](carry_field_metadata_result.json),
[cleanup](../../maintenance/Q121_16_7_FIELD_METADATA_CLEANUP.md).

## Implemented And Verified

Only the production research writer's `StudySink.rows` partition predicate
changes: one row/field per chunk for public WFO/result metadata, alongside the
existing snapshot rule. Ordinary tables retain caller pagination/default128.
No financial/core/Rust/strategy/sampler/model source or format/cap changes.
Physical chunks/IDs may differ; normalized rows, field ordering, types, nulls,
array dtype/shape/bits, provenance and complete source census must not.

The authored public fixture releases its unused typed work shape after detached
projection. Independent declaration and publication run separately; the consumer
requires successful producer receipt/custody, exact declaration/source/input
hashes and zero financial calls. Expectations are not copied from writer output.

All200fresh source nodes PASS with600complete pytest stage records, no skips or
collection errors; architecture PASS. Tests include ordinary pagination,
field-wise layouts, empty schemas, mutable-source detachment, physical-buffer
immutability, typed array round-trip, changed/missing/extra data, exhaustive tiny
real archives and declaration/producer-custody negatives. Nested `to_records()`
arrays retain existing writable-copy behavior; no broader immutability claim.

| Command | Complete custody wall seconds | Peak RSS bytes | Disposition |
|---|---:|---:|---|
| Source tests |51.348336 |232857600 |PASS |
| Architecture |43.568376 |61878272 |PASS |
| Independent declaration |211.129749 |331800576 |PASS |
| Public publication |564.483830 |493395968 |FAIL_RETAINED: time guard |

The declaration has20tables/200chunks, with8WFO and2result metadata fields in
this fixture. Its SHA256 is in the machine index. Open-work population remains
4116authored generations/7701tasks/8233spans/4117account records, not actual
executions. Original28history templates remain unverified storage inputs, not
fit authority. This is no economic evidence or general WFO field-count claim.

## Failure And Limits

The complete-command/exit guard stopped publication under the unchanged540s
registration. Actual custody elapsed564.483830s includes guard/exit processing;
this is not retrospective timeout compliance. RSS493395968B was below512MiB,
but that observed prefix does not certify the missing suffix's memory cost.

199records remain, ending at `public_meta_models`; no COMMIT. Independent
declaration still requires two chunks and final roster. Unknown partial object
blobs are preserved. Do not synthesize a completion seal or call this a resumable
WFO checkpoint. Public readback and maximal unavailable export/readback did not
run. Historical89/147prefixes and their time/RSS failures remain unchanged.
No matched speedup claim is supported by these unfinished runs.

## Resources And Next Work

Host cleanup PASS:169PIDs/8444protected files checked,266synthetic pytest files
removed without links. Observed free delta+2351104B; free12219269120B/inodes
6102923, combined retained57831424B/112MiB at receipt. Original source/data/
evidence/FAILs/artifacts/active env/offline dependencies remain intact.

Recorded commands/cleanup892.126465s plus120s conservative administrative booking
and inherited2220.709552s gives3232.836017/6000s. The booking is not a complete
external-process timing certificate. A wrong read-only log-name lookup and a
sandbox process view yielding no matching row create no host-ownership claim;
the later actual host cleanup is the authority. Both sidecars closed before seal.

Next: register a measured whole-metadata continuation before execution; reuse
200valid source nodes/declaration only by exact dependency/body/input identity,
preserve the incomplete writer, and finish exhaustive public/unavailable storage.
The source review found `StudySink.rows` outside original preparation execution,
but its module is pinned: qualify an exact method-body/source-pair exception and
publish a current114request reuse receipt before full-study admission. Do not
rebuild/redecode those requests or rerun completed financial studies.

The actual frozen route has a source upper census of115WFO/49result keys, at
most162additional journal records under field partition, not28times that number.
This is not a byte/RSS bound. Full28x128Carry, remaining route owners, Mode1
matched measurements/reset/cancel/soak and16.8remain mandatory. No native,
account/optimizer/fit/build/network/CI/release occurred in this package.
