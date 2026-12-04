# Financial stream driver, durable continuation and cold outcomes

The opt-in Python driver now exposes the28engine stream through the existing
native feedback owner. This advances R1/R2/R2B/R8/R10 in the
[full requirement register](GENERAL_COMPLETION_REQUIREMENTS.md). Acceptance
requires the private29terminal receipt referenced by the
[machine result](financial_stream_driver_result.json). Whole-program completion
remains false. No CI/release/push or default promotion was performed.

## Implementation

`NativeFinancialStreamSessionV2` binds its original request before construction,
then admits full-request extensions with an exact expected generation. New raw
financial facts declare their source clocks. The native owner retains actual
admission receipts, before-witness hashes and immutable reporting context.
The V2result binds that chain to its actual native audit header and owner;
common episode/funding/clock readers use this authority without relabeling a
later request as before-original. Pure reporting context is shared with the
existing V1adapter, whose calculation bodies remain source-joined.

The execution source is declared before execution. Native liquidity cannot mix
with recorded reports. Initial marks/configuration and risk/observation/audit
laws stay bound to the root. Admission rejects atomically before publication;
idempotent retry returns the prior receipt. A chunk result does not finalize
observations. Explicit finalization prevents new inputs. A separate process
restores against only the known root, expected packet SHA and opaque caller
schema; latest admitted reporting context is recovered from the native packet.
Existing QBTFC001and FullSession contracts are unchanged by this driver.

## Literal financial controls

The same finite controls ran on source, wheel and a wheel rebuilt from sdist.
Each target starts two distinct logical lifetimes, restores each in another
process and retains all original packets before checking money.

|Control|Independent expected book and observed result|
|---|---|
|Funding prefix|Entry3lots at120, fee1; observed right3lots despite requested99. Funding36; cash963; observation incomplete at the chunk boundary|
|Funding/correction suffix|Restore full1MiB caller; correct paid funding to72, entry to1lot at110, exit125with fee1. Cash/NAV941, gross15, fees2, net−59; one closed loss and win rate0|
|Atomic negative/retry|Changed initial mark and input at the inclusive seal both refuse; each complete before/after checkpoint is byte-identical. Valid admission retry is also byte-identical|
|Partial matcher prefix|Buy limit2at10, minimum fee1per fill, actual liquidity1at10. Pending callback at3before delayed acknowledgement/fill reports; cash978, reserved11, base51|
|Cancel suffix|Restore received callback view exactly; cancel at5prevents the declared later opportunity at8. Fill price10, economic/available2, received7; cash989, base51, reserved0, exactly one cumulative matcher fill|

Across all three targets: six logical lifetimes,12native instances, six restored
owners and nine known original fill executions: three matcher fills plus six
recorded financial facts. A funding suffix executes one new fill; a matcher
suffix executes zero. Cumulative counters do not become suffix work. No
successful financial account was replayed to repair a reader or recorder.

## Qualification and retained limitations

2,935strict-pure tests pass on source and each installed target. They block
native/Nautilus execution and are not additional financial accounts. Source
joins retain514of521parent Rust inputs exactly; seven existing driver/codec
integration files change, two focused native files are added. Accounting and
matcher mutation bodies remain unchanged. Architecture and native compilation
pass. One offline native15dev build and one743-module core wheel/sdist producer
plus one sdist-wheel rebuild are retained. This is a local artifact check.

Each current Python reader cold-checks all nine new returned books and original
outcome reports. A retained private Rust reader independently decodes all36
original checkpoints without account admission, restore or financial dispatch,
including the pending matcher prefix. Its actual packet-body bound is4MiB;
this is not a general32MiB packet certificate. Historical cold checks use the
unchanged earlier readers/oracles, current core and fenced output routing.
Original missing Rust boundaries remain missing.

All seven failed gates remain retained: initial native compilation, source adapter
tests, fixture preparation, cold readers and a documentation-link parser failure.
The parser now handles surrounding link whitespace. The source failures exposed an
extra V1header read and a missing clock-key import, both repaired before native
finance. Cold copying had lost ndarray mutability flags; the reader now creates
a new immutable view of the original bytes. A later reader assertion had also
indexed flattened matcher times as rows; it now uses the retained column schema.
These reader repairs do not replace or rerun original financial executions.

R1Bbar/controller continuation, general imported/shared-owner outcome lineage,
future action membership, actual isolated/cross native margin, general partial/
async/FX/hedge execution remain OPEN. Frozen legacy reproduction, ordinary
close-target portfolio, opt-in Nautilus owned stops and declared OHLC/OLHC paths
retain their existing boundaries. See [ADR29](../../adr/ADR-Q121-029-financial-stream-driver.md)
and [migration](migration.md).

## Resource custody

Private root `financial-stream-driver-29` has512MiB retained/2GiB scratch,
one worker and5GiB reserve beyond the remaining forecast. Only its reviewed
inactive scratch is disposable. The terminal gate performs two complete
inherited protected SHA reads around host PID/FD/maps-reviewed exact unlinking.
Sources, original outputs/checkpoints, all FAILs, exact artifacts, current and
inherited required environments, offline dependencies and history archive stay.
