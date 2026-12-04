# WFO AST Successor Closeout

**Disposition: PASS_SCOPED_SOURCE_ONLY / WFO runtime HOLD.** The approved
15-minute / 90-command-second successor started with the first read at
17:03:41 UTC on 13 November 2026; deadline 17:18:41 UTC. The global
20:22:48 UTC deadline and all old grants/FAILs remain unchanged. This report
supersedes the current matcher status only, not the preceding failure receipt
or the broader WFO/output/release holds.

## Source Repair

The reviewed call chain is now checked explicitly:

1. `build_arrays` passes the exact market inputs to `build_market_arrays`.
2. The delegate derives `n=len(idx)`, `s=len(symbols)` and allocates float64
   closes with shape `(n,s)`, retaining the declared contiguous dtype.
3. `PreparedMarketArrays` returns the same closes buffer and the wrapper
   returns `market.closes` in the declared tuple.

Missing/changed delegates, wrong index, wrong returned field, wrong dimensions,
wrong allocation/contiguous dtype and buffer rebinding do not receive this
source premise. The corresponding value-buffer fields now carry writer
references for both functions. This is a reviewed fixed-source matcher, **not
a general static proof for arbitrary future Python programs**. The 920-pin
entry rejects unrelated source changes; changing a pinned production writer
requires a new review, not an automatic digest refresh.

Only the research matcher, its tests and the successor controller change.
Production/Rust/accounting/measurement/strategy/objective/sampler/Ridge/defaults
and exact core/native artifacts remain unchanged. No new economics were run.

## Qualification And Reuse

| Work | Disposition |
|---|---|
| Targeted collection |14 nodes, PASS |
| Affected actual-source integration and module-wide import checks |2 fresh PASS |
| New call-chain controls |1 positive +11 negative, PASS |
| Unaffected prior evidence |83 dependency-verified PASS, not rerun |
| New runner controls after independent review |11 fresh PASS |
| Current distinct node dispositions |25 fresh PASS +83 reused PASS =108 |
| Field-table publication |PASS, partial bounds only |
| Architecture |PASS, repeated on final controller source |
| Native/account/optimizer/installed runtime |NOT_RUN |

Of the original 84 passing nodes, 74 codec/dtype tests retain unchanged pinned
dependencies; nine helper controls retain identical test/helper ASTs. The
module-wide import check was deliberately rerun because the module gained a
function. The old failed actual-source test was rerun, without changing its
assertions. Its old FAIL remains retained and is not counted as historical
PASS. The reuse manifest records all 83 names and their dependency rule.

Independent read-only review found no mismatch in the current pinned
preprocessor chain. It also found two controller enforcement gaps, neither
observed occurring: missing prerequisite checks and a post-command pin error
that could escape before a receipt. Both were fixed within this source-only
round, then covered by the 11 runner tests. Intent-only prior work and any
prior FAIL block subsequent commands; missing prerequisite receipts block
launch; post-command pin exceptions become retained failure text. The final
architecture command uses the corrected controller source. Earlier PASS
receipts and their older controller pins are preserved, not rewritten.

## Field-Level Result

The table contains **230 field rows across five output domains**, not 230
guide acceptance requirements or executed tests. It pins 22 source files.

| Domain | Rows | Numeric-Buffer Bounds | Scalar JSON Bounds | Full Byte Bound Unknown |
|---|---:|---:|---:|---:|
| Backtest result |32|6|4|22|
| WFO graph/metadata |142|0|0|142|
| Continuous retention |54|3|0|51|
| Export |1|0|0|1|
| Graph reader |1|0|0|1|

For the fixed 768-bar, one-symbol fixture, equity has a value-buffer upper
bound of **6,144 bytes**, base64 payload 8,192 bytes, and base64 JSON string
8,194 bytes. This excludes pandas/index/container/header/owner overhead;
`json_upper_bytes` and Python-memory bounds remain null where not proved.
Rows may overlap through aliases and must not be summed into a whole packet.

The finite roster remains 12 proposal slots and at most 23 financial
invocations **if separately admitted**, with at most five retained continuous
evaluations per four-attempt arm and two annual views. These are source
cardinalities, not work performed in this grant or economic evidence.

`UNKNOWN` here means a complete serialized-byte bound has not been proved;
it does not mean the account is incorrect or all corresponding capabilities
are unsupported. In particular, row-count bounds do not close object/string
encodings. Storage reservations remain reservations, not admission proof.

The complete-output flag stays **false**. Remaining domains are dynamic
metadata/attachments, snapshot backing owners/graph wrappers, full
PNG/SVG/PDF bytes, and complete graph reconstruction. The dtype reader's
passing controls do not certify restoration of live pointers/account state.
No truncation, audit omission, cap increase, tolerance change or economic
waiver was used.

The immutable field artifact is
`.maturin/q121-16-8/attempt-001/wfo-ast-01/field-bounds.json`, 155,059 bytes,
SHA-256 `57e1a4a6a435dc96ef0d1ee5dce5407efe537ee815bcfe1062ebbee2cdaa75e0`.
See [the structured summary](WFO_AST_SUCCESSOR_RESULT.json),
[registration](WFO_AST_SUCCESSOR_REGISTRATION.md) and
[preceding failed round](WFO_SOURCE_REPORT.md).

## Budget And Cleanup

Six guarded commands took 4.919166 seconds total; preparation took 0.227488
seconds and host cleanup 0.211111 seconds. With a conservative 35-second
allocation for reads, authoring/review metadata and local commit, command
accounting is under 41/90 seconds. Peak owned RSS was 94,425,088 bytes. No
resource/output cap or old deadline changed; all work closed within 15 minutes.

Host cleanup checked 174 PIDs, found no busy owner, protected 25 retained files
and 920 source pins, removed exactly the registered scratch, and reclaimed
323,584 allocated bytes with the same observed free-space increase. Scratch
is zero. All five exact-artifact references rehashed identically. Original
source/test snapshots, failures, logs, JUnit and predecessor receipts remain
retained. No private alpha/data, active/offline environment or other service
was touched. The read-only reviewer is closed; no background worker remains.

## Next Boundary

This closes the approved AST/negative-tests/field-inventory/architecture/cleanup
successor. It does **not** close full WFO runtime qualification, the parent
night package, Q121-16.8 or release. Broader telemetry/domain/performance holds
are unchanged. Any further output-contract/bound work or exact-artifact
runtime requires its own explicit scope/admission; expired runtime authority
has not been reused and no finance is implicitly authorized.
