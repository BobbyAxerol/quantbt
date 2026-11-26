# Native session checkpoints

The [current acceptance report](upgrades/q121-16/COMMITTED_HISTORY_RESTORE_REPORT.md)
qualifies explicit NativeFullSession continuation in the local native06 wheel.
Use its exact descriptor and artifact join. The package version `0.4.4` alone
does not identify this capability. Ordinary backtest entry points retain their
existing behavior; arbitrary Python strategy/reducer state needs a caller codec.

For this owner, `runtime_status.equity` is marked NAV while positions are open.
Flat terminal cash values and closed-trade PnL are reconciled separately.

The old committed checkpoint incorrectly reused bar-rollback history cursors.
It could retain aggregate cash while losing outcome rows, panic when restoring
owner command history, and admit different capture or lot configurations. Full
committed snapshots now copy retained event, owner, command, alias, target and
protection history. Per-bar rollback keeps its existing cursor protocol.

## Explicit durable API

Before constructing a session, require
`event_session_checkpoint_descriptor_v1()` from the native extension. Its state
schema is `quantbt.full_session_checkpoint.v1`, authority is `FullSession`,
`durable` is true, and `financial_replay` is false. Missing descriptor means the
installed native wheel does not support this contract.

Configure both source and target with `set_output_mask(7)` before typed
chronology steps; that transport accepts masks0..7. At a committed boundary
of `FullReactiveSessionCore`:

```python
checkpoint = session.durable_checkpoint_v1(
    "my_strategy_driver.v1", driver_codec.encode(driver_state)
)
```

Persist these bytes. In a new process construct a fresh session with the same
immutable market, range, account economics, clock/profile, output mask, capture
limits, lot/minimum rules, liquidity capacity and liquidation policy. Configure
order views/journal consistently. Source command metadata, pending orders and
owner history come from the snapshot. Then restore once:

```python
driver_state = driver_codec.decode(
    fresh_session.restore_durable_checkpoint_v1(
        checkpoint, "my_strategy_driver.v1"
    )
)
next_bar = fresh_session.runtime_status()["next_bar"]
# Advance only bars at or after next_bar.
```

The strategy driver must encode its own decisions, RNG/model state, ID namespace and report
cursor/pending-publication state when needed. The native wrapper separately
retains its nineteen output/cursor/cache fields, including cumulative fees and
last committed typed output. Do not infer arbitrary Python object state from
the native account. A legacy `NativeFeedbackSessionCore` FullSession variant
has the same explicit byte methods; implicit pickling remains unavailable.

The envelope uses `QBTSC001`, a bounded typed little-endian body, exact floating
bits and SHA-256 integrity. Immutable market identity includes every OHLCV,
funding and clock array bit, including future unvisited data. Equal newly
prepared arrays can restore across processes; a different bit, schema, fee,
rule, capture owner or dirty target is refused. Runtime epoch, cancellation and
deadline belong to the new target lifetime. This checksum is an integrity check,
not authentication or a strategy-code serializer.

Maximum body is32MiB. Explicit caller bytes are bounded by1MiB; for the reactive
wrapper that bound includes its typed output cache and caller payload together.
Oversized/incompatible snapshots are refused. Keep the exact qualified native
artifact/financial ABI; no cross-version/platform compatibility is implied by
the package version or format magic alone.

## Qualified behavior and remaining work

Thirteen two-process controls cover paid funding, funding preempting V5 input,
actual full closeout, separately attributed insolvency, partial TP followed by
its remaining stop, and conditional target limit entry followed by TP. Source
and both current installed compositions are checked. Full retained history and
cached outputs match before advancing; actual fills/costs and closed episodes
are then checked independently. Historical failures remain recorded.

The separate financial feedback/CarrySession owner is not covered by these byte
methods. General product/correction/carry/action/FX/hedge restoration and
arbitrary Python callbacks remain required implementation. Native synthetic
OHLC capacity and declared OHLC/OLHC paths retain their stated assumptions.
Nautilus has its separate owned-stop contract. Frozen V2/V3 reproduction and
ordinary close-target portfolio allocation keep their documented scopes.
No CI/release, default promotion or unrelated arb/orderbook/FFI phase is included.
