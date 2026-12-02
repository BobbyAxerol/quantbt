# Native Event Contract Registry

The canonical machine-readable source is
[`contracts/native_event_contract_registry.json`](../../contracts/native_event_contract_registry.json).
Python and Rust identifiers are generated from that file by
`tools/generate_native_event_contracts.py`. The canonical JSON payload has
SHA-256 fingerprint
`601d639f1c398ac81f3c8231c30d067372c80e71ae4e5f097182f00c5c91f05d`.

## Contract Taxonomy

| Classification | Meaning |
|---|---|
| `CERTIFIED_CURRENT` | New behavior with explicit contract and Python/Rust parity gates. |
| `LEGACY_FROZEN` | Reproducible historical behavior retained for compatibility. |
| `UNSPECIFIED` | Behavior not yet suitable for a production claim. |
| `KNOWN_DRIFT` | Public metadata and implementation differ; migration is explicit. |
| `FUTURE` | Schema reservation only; no execution capability is advertised. |

## Versioned Event Contracts

### `event_lifecycle_v2_next_bar_close`

This is the honest name for historical native-event V2 behavior. A command
effective on bar `t` uses `close[t]` for market execution. Limits and stops use
the legacy unordered OHLC range rules. It is classified `LEGACY_FROZEN` and
must retain its historical equity, fill, event, fee, funding, and liquidation
outputs.

### `event_lifecycle_v3_next_open`

Historical V3 results use the actual `open[t+1]` for market execution
after observing close `t`. Favorable limit gaps receive the open price.
Adverse stop gaps execute at the worse open. Where the trigger and limit
of an unarmed stop-limit are both crossed without a known path, the trace
records the ambiguity and the order remains armed.

Public execution and planning requests using this ID, its aliases
`event_v3` or `lifecycle_v3`, or numeric code `3` raise
`EVENT_V3_RETIRED`. The registry entry and wire code preserve historical
trace and result identities.

### `event_lifecycle_v4_chronological`

For supported next-open execution, explicitly use `ChronologicalOHLCV1`
with verified `opening_ns` and a declared joint `OHLC` or `OLHC` path.
See [OHLCV execution](../ohlcv_execution.md) for data requirements and
the supported public route.

## Clock Order

V2 uses the following account phase order. Historical V3 traces retain
this ordering. V4 has its own chronological phase sequence.

1. Mark carried positions to close.
2. Evaluate intrabar liquidation.
3. Apply close-timestamp funding.
4. Evaluate close-margin liquidation.
5. Expire GTD orders.
6. Apply effective commands.
7. Match active orders under the selected fill policy.
8. Activate children and cancel OCO siblings in sequence order.
9. Evaluate post-order liquidation.
10. Record the post-bar snapshot.

Bar zero is the immutable initial-state snapshot. An explicit command mapped
to bar zero is retained as `CommandOutcome.OUTSIDE_TAPE` and does not mutate
the account. An explicit tape command mapped to the final market bar may
execute on that bar; a command emitted by a reactive strategy after the final
callback has no next bar and is retained as outside-tape intent.

The sequence is a deterministic research contract. It is not advertised as a
clone of every venue's matching engine.

## Lifecycle Vocabulary

`CommandOutcome`, `OrderStatus`, and `LifecycleEventKind` are separate concepts.
A successful cancel command is `CommandOutcome.ACCEPTED`; it is never described
as a filled order. Partial fill is reserved in the state model but remains a
capability-gated feature. The registry transition table is executable test
input in both Python and Rust.

Audit results expose `command_outcome_report_v1`,
`lifecycle_event_report_v1`, and `event_phase_trace_v1`. Every phase-trace row
carries `bar`, `timestamp_ns`, `phase`, and a deterministic global `sequence`.
The Python oracle also exposes per-command `fill_policy_diagnostics`; Rust
records fill reason and ambiguity codes on `fills_report`. Both routes publish
the selected policy IDs in `event_clock_contract`. Legacy reports remain
present for compatibility and are not silently reinterpreted.

Python and Rust build the command-outcome projection from the same immutable
compiled command tape and the backend lifecycle stream. Report construction is
outside the execution hot path and does not mutate matcher or account state.

`EngineDiagnosticsV1` is opt-in through `diagnostics=True`. It reports exact
bar/symbol/command/fill/event counts, implementation scan counts, retained
output bytes, and prepare/engine/report timing. Enabling diagnostics must not
change positions, fills, equity, fees, funding, margin, or lifecycle events.

## Compatibility

Legacy aliases such as `event_lifecycle_v2` resolve to
`event_lifecycle_v2_next_bar_close`, the stable endpoint's compatibility
default. V4 requires explicit selection and input validation.
