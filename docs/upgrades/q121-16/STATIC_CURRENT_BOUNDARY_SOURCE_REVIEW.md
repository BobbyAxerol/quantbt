# Supported Static Terminal Capture Source Review

21 November 2026, current source; review only, not a runtime receipt.

The private `DetailSink::last_reject_code` returns zero for `CountOnly`. This
does not establish an exposed terminal-state bug. FullSession installs its sole
static terminal capture in `run_typed_output_with_requirements_v1` only when
`retain_detail` is true. The same predicate selects fills/events output bits;
normal and chronological stepping consequently use `DetailSink::Collect`.
Audit caps zero/one truncate retained arrays after processing, not this sink.
OutputRequirementsV1 rejects inconsistent profile/detail combinations.

Constructors start without capture; reset clears it. Failed tape execution
clears it; successful execution takes it before returning. Checkpoint capture/
restore and overlapping transactions reject an active capture. Public masked
steps may use CountOnly but cannot install the private terminal capture.
No supported path combining active terminal capture and CountOnly was found.
Hypothetical private field injection or an unsupported panic recovery is not a
public capability or a reason to change accounting/runtime here.

Authorities, all included through the full Rust source pin roster:

- `rust/crates/quantbt-engine/src/session.rs`: DetailSink getters, step sink
  selection, sole StaticTerminalCaptureV1 constructor call, output mask,
  execution success/error cleanup and reset.
- `rust/crates/quantbt-engine/src/session/chronology.rs`: same detail predicate.
- `rust/crates/quantbt-engine/src/session/checkpoint.rs` and `transaction.rs`:
  active-capture exclusions.
- `rust/crates/quantbt-engine/src/output/static_tape.rs`: validated requirements
  and cap semantics.
- `rust/native_event/src/lib.rs`: immutable request cap getter and actual
  payload retention fields; no invented output `detail_row_limit` field.

Independent source review confirmed the cap getter mismatch in the draft
harness before sealing or financial execution. The draft was corrected to
read request identity from `audit_detail_row_limit` and validate actual detail
arrays/counts, dropped rows and truncation separately. No account consumed,
no Rust patch/build and no old failure converted to PASS by this correction.

The registered sixteen current invocations remain necessary to qualify actual
public profiles, rejection counts, terminal codes, reset/fault recovery and
escaped owners. Only their eventual saved receipts may assert runtime PASS.
