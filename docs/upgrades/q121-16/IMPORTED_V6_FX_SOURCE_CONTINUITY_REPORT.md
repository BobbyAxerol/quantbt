# Imported V6 FX source continuity

The prior wheel preserved the numeric opening FX quote. A successor could
still bypass the original FX source checks by starting a detached V6 owner.
The same uninterrupted account rejected a later event from another source
with a regressed revision. The detached owner accepted it and assigned
10 reporting units to a fee of one foreign unit. The authorized next
observation assigned 2 reporting units to that fee. The cash ledger remained
[1269, 0, 1104, 0] under both isolated and pooled cross margin.

A sealed predecessor that activated native FX invalidation and recovered
its quote carries its last committed source state into the new native
account. This state includes the event, source and sequence, economic,
availability and receipt clocks, and revision. The same source ID and a
larger sequence are required, along with monotone revision and economic and
availability times. Recovering after invalidation requires a later economic
observation. An intermediate owner without any FX dispatch keeps the
source state for its successor.

The constructor and append check the inputs before the account publishes
any change. A failed append keeps the checkpoint and admission generation
unchanged. Restore reads the checkpoint's exact dispatched observations
and checks the native validity state and quote frame against them.
The public SDK and direct native factory share the same guard. Passive V6
reporting joins also check the original native observation sequence.

With the valid observation, reporting fee at the exit is 2. Total
allocated fees are 14, funding is 14, closed net PnL is -27 and two
completed actions give a 50% win rate. Restoring an already processed
checkpoint books zero additional fills.

Use a native wheel advertising `financial_imported_fx_source_boundary_v1`
when a detached predecessor supplies active source authority. Its prior
native packet identity included the numeric quotes, and the new
identity also seals the inherited source clocks. For older packets on
that path, reopen from the original authorized input and keep the prior
checkpoint with its recorded scope. A predecessor whose last FX observation
invalidated the quote still requires full-state continuation at that point.

General cross-owner FX policy changes, historical packet migration,
outcome and restore, native margin and hedge, partial liquidity and
asynchronous action authority remain open. Historical Rust cases with
missing evidence, opt-in Nautilus owned stop and modeled OHLC/OLHC paths
retain their dispositions. CI, release and default promotion were outside
the run.

The source and both exact installed roles each passed 61 affected native tests. Each role restored four source-authority packets and refused eight older packets that require reopen. The source also passed 3319 strict tests. The native run passed 1035 unit tests and 47 product tests. Twelve unit tests were ignored by the native roster. The bounded cleanup inspected 175 host processes and left zero bytes in lane scratch. Available disk increased by 24576 bytes during final cleanup.
