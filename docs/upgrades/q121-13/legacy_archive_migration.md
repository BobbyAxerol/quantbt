# Explicit Legacy Archive Migration

Never execute alpha/notebook code or deserialize pickle to discover equity.
Keep the original archive unchanged. Supply a reviewed `EvidenceManifest` and
an exact column mapping to `LegacyEvidenceAdapter.from_frame`. Explicitly bind
time in UTC epoch nanoseconds, equity units, availability, validity and segment.
Do not infer currency from ticker, flows from equity jumps, or knowledge time
from file modification time.

`evidence_from_backtest_result` reads the actual retained `BacktestResult.equity`
without using the legacy daily forward-fill property. It can prepend only the
explicit scope-entry capital. Flow knowledge comes from the caller's manifest,
not from this adapter. Costs are already in authoritative economic equity and
are not subtracted a second time. Parameter schedules retain a schedule digest.

Q121-04/12 `NativeFinancialReplayResult.nav` and per-account NAV are terminal
valuations, not a time series. They do not, by themselves, supply exact TWR.
Retain the structured financial facts and request a fully valued history with
boundary flow valuations. Do not synthesize a sleeve NAV, rerun accounting, or
relabel physical-funds growth as performance. A result with unknown flows may
still show physical funds while exact investment metrics remain unavailable.

Write canonical sidecars only to a separately authorized new output directory.
Original/reconciled revisions coexist with explicit supersedes lineage. A
restatement never rewrites an earlier decision vintage. Incomplete/failed data
remain recorded as such; they are not silently promoted during migration.

See [contracts](apf_contracts.md) and the
[public example](folder_and_frames_examples.py).
