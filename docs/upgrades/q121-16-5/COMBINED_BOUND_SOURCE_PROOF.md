# Q121-16.5 - Declared Header Refinement And Limits

## Scope And Approved Amendment

The owner approves [breakdown and source-proven refinement](COMBINED_BOUND_DIAGNOSIS_PROPOSAL.md)
and the [registration](COMBINED_BOUND_REGISTRATION.md). After the complete
diagnostic consumed the remaining evidence headroom, the owner separately
approves **retained evidence 2.25 MiB**, keeping all output caps unchanged.
Keep all old FAILs, original manifests and the full baseline breakdown.
No native/account, market-payload read/decode, build, network, optimizer,
CI/release or phase 16.6. No accounting, risk, economics or engine changes.

## Baseline Diagnostic

The sealed `g-bounds-diagnostic-01` command completes without capture. Its
lossless 835,687-byte JSON table is retained as 72,915 gzip bytes, with raw
SHA256 `c3724d355a511afc6eb18e1e35ac7e7eb4d11c5ce9a5a2deeac4bb0b0a27326f`.
All seven requests have 200 arrays and payload/NPY/archive bounds within caps.
Only the 256 KiB header inequality fails on six cases:

| Case | Coarse header upper, bytes | Failed constraint |
|---|---:|---|
| D01N | 261,173 | None |
| D04 | 329,109 | Header |
| D05 | 329,109 | Header |
| D06 | 307,962 | Header |
| D07 | 310,474 | Header |
| D08 | 370,812 | Header |
| D09 | 378,812 | Header |

These are source-domain bounds, not measured native output sizes. The diagnostic
PASS means the table was exported, not output qualification. Root/nested field
rows overlap; only disjoint sibling contributions may be summed. Full paths,
counts, compact JSON/node estimates, array/NPY bytes and constraints are kept.

## Exact Existing Serializer Bound

`campaign164_store.json_bytes` uses `json.dumps(indent=2, sort_keys=True,
allow_nan=False)` plus a newline; `packets._encode` writes the captured root
unchanged. The new opt-in `indent2_v1` computes indentation at each actual
container, replacing the previous global `nodes * (2*max_depth+8)` allowance.
The default `legacy` bound and its fingerprints remain unchanged.

For a nonempty object with n fields at depth d, bytes are braces plus
`sum(JSON(key) + ': ' + child)`, n-1 commas, n line breaks/indents of
`1+2*(d+1)` and closing line/indent `1+2*d`. Arrays/lists use the same line
accounting without keys. Native/tagged `$object` wrappers add a real container
level; array placeholders retain every alias and use the existing four-digit
name domain. Nullable containers take max(null, container); UTF-8 escaping,
scalar number upper lengths and original NPZ/deflate envelopes remain intact.
No actual serialization format is changed.

Independent Python JSON tests cover nested/empty/nullable/tagged containers,
Unicode/escaping, placeholders and aliases, plus default-bound equivalence.

## Source-Restricted Text Domains

- Algorithm Debug descriptions keep the existing 384-byte length bound.
  `AlgorithmTraceKindV1` and `OrderCommandV1` have numeric/enumerated payloads;
  the only string variant is `Stopped`. Every `stop` call in the pinned
  execution/reports modules supplies an uppercase-underscore literal. Thus
  Debug has at most two quote/backslash escape characters. The checked new
  `printable_ascii_2escapes` domain bounds JSON as `2+L+min(2,L)` and rejects
  violations without trimming. This is not applied to arbitrary callbacks.
- `submission.rs` assigns early-rejection reasons from eight reviewed literals:
  `ORDER_ID_ALREADY_USED`, `UNKNOWN_ORDER`,
  `ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED` (36 bytes),
  `PRICE_AMEND_REQUIRES_LIMIT`, `ORDER_ACTION_ALREADY_PENDING`,
  `ORDER_NOT_WORKING`, `ORDER_REVISION_ALREADY_USED`, `ORDER_HISTORY_CAPACITY`.
  Only that field is reduced from 128 to 36; it still permits normal JSON
  escaping in the bound.
- Exact D04/D05/D08/D09 plans are non-atomic concurrent/hedge-after-primary,
  with only `PackageTrade` nodes, no risk recovery, financial/carry nodes or
  recorded reports. Their trade/hedge/cancel trace callsites pass `None`;
  constructor trace is empty. Refine `trace_reasons` **items** to null, keeping
  the entire sequence/count/field. Deadline, rejection, cancellation and residual
  state reasons remain in their separate fields. D06/D07 atomic traces are
  deliberately not narrowed: `failure_reason` can forward `InvalidInput` text.
- `carry_outstanding` is not made empty and its count is not reduced. Open
  positions, funded reservations and failure diagnostics remain represented.

The relevant Rust, serializer and helper hashes are component-authenticated.
Input identity already locks every economic/policy field; unsupported/new
requests cannot borrow these text rights. Changed source invalidates proofs.

## Explicit Unclosed Source Claim

The static review found the 65-byte risk reason
`order risk initial deficit requires a nonreversing risk reduction`.
Therefore 64 is not a general bound for report/atomic reasons. Both retain the
parent 128-byte domain, but this grant does **not** certify an exhaustive
transitive maximum. Certificates distinguish declared wire fit from actual
source closure: `declared_output_bound` may fit while
`actual_source_certified=false` and `complete_output_bound=false` with a named
reason-closure obligation. Native remains unauthorized. This additional
fail-closed restriction is not a waiver or a synthetic/native parity claim.

## Final Admission And Cleanup

Diagnostic measured debit takes source upper to **714.7320852278848 / 900 s**,
without a new final allowance yet. The source successor has at most **51 s**,
including 30 s final diagnostic/metadata/cleanup reserve, in the original
180-second allocation. One worker/thread, RSS<=512 MiB, scratch<=32 MiB,
retained<=2.25 MiB, phase nonraw<=96 MiB, disk reserve>=5 GiB+512 MiB.

Manifest references reconstruct full pin/stat tables; deterministic gzip keeps
full diagnostic/result/certificate JSON. No old evidence is rewritten. Final
source diagnostic must fit every declared constraint before collection/tests;
only then run affected/unrun synthetic proofs and architecture. Reuse unchanged
foundations/resolver/count tests with explicit reconciliation. Stop at first
failed sealed command, no retry. Only exact ignored source-successor scratch
may be removed after host checks; preserve all artifacts/data/environments.
