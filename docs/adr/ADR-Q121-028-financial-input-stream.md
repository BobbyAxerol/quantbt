# ADR-Q121-028: Root-bound native financial input continuation

**Status:** Engine foundation. Opt-in public integration is specified by
[ADR29](ADR-Q121-029-financial-stream-driver.md); general completion stays OPEN.

The financial owner previously needed the full immutable request at construction
and restore. Newly learned events must append to the existing account and causal
clock, preserving committed money and received actor knowledge. Reconstructing
a fresh account by replay is not continuation.

Use pure shared admission preparation plus an explicit V2 owner token and
generation receipt. Retain prior fact/clock identity, distinguish actual external
membership from generated events, stage checks atomically and require explicit
clocks for new raw facts. Keep all existing financial mutation handlers. The
typed advance declares a bounded chunk cutoff without finalizing the run.

Use a separate QBTFC002 envelope for the session, stream authority, driver
metadata and opaque caller state. Bind decoding to the pristine original root
and expected complete packet SHA; validate off-target, then rotate account,
liquidity and observation-cache authority through the existing fork. Keep the
old envelope and session field layout intact. Caller1MiB and driver4MiB are
independent bounds within the32MiB packet bound; raw metadata byte decoding
keeps identical wire bytes and the old sequence/map/string limits.

Do not relabel a later full request as BEFORE_ORIGINAL_EXECUTION. Public
integration must bind the original root before execution and each append before
its suffix, retaining the actual native admission chain. Shared-owner action
membership, bar/controller extension/finalization, isolated/cross margin and
hedge economics need their own shared-contract implementations and evidence.

See the [requirements](../upgrades/q121-16/GENERAL_COMPLETION_REQUIREMENTS.md)
and [engine report](../upgrades/q121-16/FINANCIAL_STREAM_CONTINUATION_REPORT.md).
Whole-program acceptance and default promotion do not follow from this ADR.
