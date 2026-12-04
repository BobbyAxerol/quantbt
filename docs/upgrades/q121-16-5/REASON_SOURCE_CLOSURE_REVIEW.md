# Q121-16.5 - Transitive Reason Source Review

## Disposition

**REVIEWED_SOURCE_PROOF_COMPLETE_FOR_SEVEN_FIXED_REQUESTS; EXECUTABLE_BINDING_PENDING.**
Owner approved this source review and drafting a separate native admission,
not native execution. See [registration](REASON_SOURCE_REVIEW_REGISTRATION.md),
[review facts](reason_source_review.json) and
[proposed admission](COMBINED_NATIVE_ADMISSION_PROPOSAL.md).

The 128-byte raw report/atomic-reason domains are supported by the pinned
source superset **and** typed provenance below. This is not a measured native
maximum, a general Rust API guarantee or a new pytest/native PASS. Existing
seven certificates remain unchanged/declared-only until a new opt-in binding
and its negative tests pass. The pure target remains311 reviewed PASS, with no
new test execution in this review. Q121-16.5 remains OPEN.

## Source Inventory And Premises

One metadata-only inventory inspected198 account/orders/session/domain Rust
files, pinning all of them. Its20 excluded test-module paths stay inside the
source-set identity;178 files/1,921 string-token groups were scanned, with
zero lexical errors. Some `*_tests.rs` and inline tests are conservatively
included, so178 is a scanned superset, **not178 production modules certified**.
The command's exact spelling/filter/lexer are recorded in the registration.

Maximum full source spelling is109 UTF-8 bytes, including delimiters, in
[effective_rules.rs](../../../rust/crates/quantbt-engine/src/account/carry/orders/effective_rules.rs#L45):
the fee-volume/direct-market reconciliation diagnostic. Keep109 as a loose
payload bound rather than subtracting quotes. This is below128 without
narrowing the declared domain. The earlier65-byte risk reason is covered;
it was a counterexample to64, never an exhaustive maximum.

Source-set SHA256:
`35eb858bbb7e99ec7063936d9862fbe1637a8a49fe1ba2e77f3ab16c456d7df5`.
Installed Pygments Rust lexer SHA256:
`eea0f7286562afeb5459ffdb3c1b78117f25f5a2167bc4db94c08523be68a2b7`.
It is a lexical inventory, not a Rust compiler/reachability proof. Manual
provenance review is therefore required, not replaced by its maximum.

Four escaped-literal exceptions were examined: `quo\\nte` is in the
`#[cfg(test)]` module in quantity_contract.rs; the other three are byte-string
canonical-hash domain markers in trace_v2.rs/linear_v1.rs, not string-valued
report reasons. The sole include_str is the numeric test corpus under that
same cfg-test module. No production concat/include/env/stringify/leak/unsafe
manufacture of reason strings is present in this source closure. NumericError
fields remain static; arbitrary Python/user strings cannot enter these
registered reason channels. A new module/input/source invalidates the proof.

## Typed Provenance

| Channel | Source And Preservation |
|---|---|
| Exact ingress | combined_requests.py:187/211 enumerates D01N/D04/D05/D06/D07/D08/D09 and compares full immutable request identity. No callback/recorded-report reason ingress. |
| Early rejection | submission.rs:20 has `Option<&'static str>` and eight literal producers; scheduling.rs:150 and admission.rs:50 preserve the value. |
| Order admission | admission.rs:69/99 maps business failures to fixed literals or forwards risk InvalidInput unchanged; quantities.rs:103 owns its fixed business-error mapping. |
| Transitive risk/fill | native_currency/types.rs:14 has `InvalidInput(&'static str)`; carry/orders/risk.rs:295 and completion.rs:55 preserve it, including cloned completion rejection. fills.rs:147/166 forwards or maps fixed literals. |
| Order export | emission.rs:51 assigns the supplied reason; reports.rs:287 and native order_output/execution_api.rs:382 copy it, not Debug-format it. Acceptance reports carry None. |
| Atomic planning | packages/atomic.rs:95 stores/records failure_reason from atomic_contract. D06/D07 keep ordinary child admission/fill checks; they do not bypass the transitive account authority. |
| Atomic failed transaction | atomic.rs:168-190 discards failed-workspace effects, then finish_package_atomic receives failure_reason. atomic_helpers.rs:13 returns InvalidInput's unchanged static reason or one of eight fixed fallback literals. |
| Atomic publication | atomic_helpers.rs:344 assigns the same reason to state and trace; native order_output/packages.rs:167/209 copies it. Client feedback can substitute the fixed ATOMIC_REJECTED literal, never an expanded error string. |

The main reviewer traced atomic propagation. An independent read-only reviewer
confirmed the report/risk/emission chain and fixed-request ingress. D01N's
generated reduce-only/GTD protection branches are retained, not assumed absent.
No public financial input or Rust implementation was modified to fit this proof.

## Other Formatted Channels

Report reasons are **not** the formatted exception or carry-outstanding fields.
Those retain their separate domains:

- FinancialError::NumericContract is constructed only by From<NumericError>.
  quantity_contract.rs:26 supplies its static code catalog (all<=32 bytes);
  field sources are bounded by the109-byte superset. Conservative Debug upper
  `32 +109 +32 =173` bytes includes labels/quotes/punctuation. InvalidInput
  needs at most109+32=141. Other enum variants have no dynamic fields.
- carry/runtime.rs:381/674 adds at most32 bytes to an error, so<=205 fits the
  existing256-byte outstanding domain. The balance diagnostic at394 uses only
  account/currency IDs and six signed counts:81-byte full format spelling plus
  10+10+6*20 digits/signs is<=221. Open-position/reservation strings are smaller.
  Product/claim/redemption branches are absent in these exact requests; no
  outstanding record/count is deleted to obtain fit.
- FinancialReplayFailure Display adds `; failed_operation=...` with an optional
  u64; use another64-byte envelope. The known native exception prefixes add
  at most64. Hence a loose173+64+64=301-byte message upper fits1024. This does
  **not** admit arbitrary Python/OS exceptions or extend the existing five-frame
  controlled catch boundary. Unknown exception/attribute/chain remains HOLD.
- JSON escaping is still charged by Layout's printable-ASCII rule (up to2 bytes
  per payload byte); no assumption that a128-byte string is128 encoded bytes.
  Debug descriptions keep their separately reviewed two-escape domain.

## Whole-Output Consequence And Missing Binding

Keeping all original128/256/1024 domains means the seven previously computed
wire inequalities do not change. No smaller rows/text length, dropped history,
omitted alias/risk field, compressed-ratio assumption or output-cap increase is
needed. Header uppers remain201610/239670/239670/249258/251006/253800/258736B;
200 array occurrences each. D09 has3408B header headroom.

The mathematical source premise is now reviewed, but executable closure is
**not** silently enabled: combined_closure.py still returns false source/
complete-output/native flags. Next preparation must bind this source-set and
review to the exact request/wheel/plan, reject source/roster/hash drift before
mutation, and test whole-packet/custody prerequisites. Only a separately
approved native run may produce native conformance. Exact G01-G03 remain
ingress-held; D01N is a separate semantic variant, not their replacement.

## Cost, Cleanup And Next Decision

Inventory3.905577086028643s, peak22,237,184B. Charge the full11s review/
metadata upper conservatively, including source inspection/final verification;
source upper853.1328800616669/900s, prior90s grant86.60550743283238/90s.
No reset; native debit577.6772434144054s unchanged. No `.maturin` write, scratch,
staging, account, new unit-test receipt, deletion or reclaimed-space claim.
Combined retained stays2,359,296B and phase nonraw64,757,760B. All old failures,
source/data/private alphas/artifacts/envs are preserved. See
[no-scratch cleanup record](../../maintenance/Q121_16_5_REASON_SOURCE_REVIEW_CLEANUP.md).

Recommended next grant has **two explicit gates**: source/cold binding with
128KiB new evidence, then up to seven terminal native sessions under its own
32MiB retained admission. The proposal stays within the existing96MiB phase
cap and leaves old2.25MiB untouched. Neither grant is activated by this report.

Final metadata readback PASS in1.028448s:198 review-source identities,1283
unchanged source pins, five prior artifacts/36 transitive evidence hashes and
the exact retained stream hash reconcile. Forecast sums, scoped Markdown
links/anchors and whitespace PASS. Retained/phase sizes remain unchanged;
free disk11,940,737,024B, free inodes6,201,247 and available RAM7,728,517,120B
meet current review floors. No new architecture/domain/native test is claimed.
