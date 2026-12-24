# Native session checkpoints

## Sealed modeled working order handoff

The audited Rust V6 stream can transfer ordinary modeled spot and
linear working orders to a fresh owner. Request
`financial_imported_modeled_working_orders_v1` together with the
modeled terminal receipt capabilities at original admission. The
sealed prefix retains the current limit, outstanding reserve, original
opportunity clock and remaining liquidity, and pending client receipts
and declared amend/cancel effects.

Finalize the predecessor at the intended cut and attach its complete
original request chain with `with_action_fx_basis`. Export
`action_prefix_for_import()`. Create the successor at the same opening
timestamp with the sealed balances, positions, reservations, price
clocks, risk and order policy. Pass the prefix as
`imported_action_prefix` to `NativeFinancialStreamSessionV2`.
When the predecessor already registered future client submissions,
the /139 pair carries them without a second user submission. A
predeclared command keeps its original source and receive time.
The successor request supplies only new inputs.

With the /140 pair, a registered modeled quote may cross the cutoff
without a working order. Its original market identity and availability
clock still govern matching. An original incremental recorded-fill event
retains its operation and order ownership until exchange dispatch. At
a cut after settlement but before receipt, only the client receipt
remains pending. Omit carried event rows from the successor request.
These controls cover quote opportunities and original recorded fills.
Future depth checkpoints and revised reports retain their other restore
requirements.

The /141 audited recorded stream also carries registered cumulative
confirmations and corrections to earlier linear fills. The immutable
working snapshot provides reserve state and the correction journal.
Transfer keeps the original report and financial operation identities.
Grouped or batched corrections registered beyond the cutoff still need
their own detached authority.

An operation or source ID that posted before the cutoff stays spent for
every later owner in the chain, also after a checkpoint restore. A new
report that reuses one is refused as a duplicate conflict and posts
nothing. A linked correction may reuse the source of the fill it
corrects when it carries a later source revision. The pair advertises
`financial_imported_spent_identities_v1`; a core and native wheel
without it cannot open an imported prefix. Prefixes exported earlier
already hold the rows this check needs.

The /142 audited recorded stream carries a pending atomic correction
event and all of its orders through the same sealed boundary. Its
linked claim-restatement authorizations travel with the batch. The original
exchange and receipt clocks govern each claim and visible order update.
Leave all carried rows out of the successor inputs.

The /148 wheel pair can restore a paid futures claim as detached correction
authority. The dormant claim carries no outstanding amount until a valid
revision reopens it. A checkpoint before or after reopening preserves
payment history, claim vintage and pending client receipts.

When an expiry claim remains open, the /147 core retains the prior native
terminal cumulative journal for authorized corrections learned after the
cutoff. The original claim and pending client receipts remain part of the
detached history while the existing matcher checks each authorization.

The /146 recorded stream can retain a complete native futures book
at an unpriced maturity boundary with the official fixing. After
booking it carries the original position and reserve effects through
the client receipt, while NAV and outcomes at the unpriced point
remain unavailable.

The /145 recorded stream carries live linear futures profiles and
official fixing state. Its sealed product schedule keeps original
expiry and payment inputs and allows the native book to retire
working orders at expiry once.

The /144 recorded stream carries the native position-lot journal for
late funding entitlement within the audited predecessor history. The
original economic clock determines eligibility and availability
limits its revision knowledge. The reader supports original /143
funding checkpoints.

The /143 recorded stream transfers audited funding obligations and
payment revisions through a detached cutoff. Register only new funding
rows in the successor. The source event and client receipt retain their
original clocks. A late entitlement at or before the opening timestamp
needs the original historical position book.

A submitted placement whose original exchange-arrival event is still
pending can transfer before its first order report. The successor keeps
the submitted phase, command terms and due time. Its original
admission and matcher decide any subsequent reserve or fill.

A dispatched placement that awaits its declared exchange response uses the
same checkpoint path. Its order stays Submitted with no booked fill or hold
until the original response takes effect. The client receives the original
outcome at its receipt time.

Append later opportunities with new event IDs, source-sequence pairs and liquidity IDs. A checkpoint of
the successor can be restored with its original successor request and
the same prefix.

[Working handoff qualification](upgrades/q121-16/MODELED_WORKING_HANDOFF_REPORT.md) and
[migration](upgrades/q121-16/migration.md).

[33 durable callback controller](upgrades/q121-16/BAR_CONTROLLER_RESTORE_REPORT.md)
adds QBTBC001 around unchanged QBTBS001: bounded4MiB typed Python state, complete
native1MiB caller budget, shared command/order identities, queued commands,
histories/reducers and actual restored input views. Use the original known
full-source start0 root and trusted original whole-packet SHA256; the fresh-owner
factory returns only after native/Python validation. It never replays the prefix
or mutates a live owner. Source/installed/cold/terminal custody govern scope.
Typed score counters and restored path ownership are checked explicitly.
General durable/outcome/margin/async/FX/hedge compositions and nonzero stream
windows remain OPEN. Raw QBTBS001 alone still lacks Python callback state.

[32 callback controller](upgrades/q121-16/BAR_CONTROLLER_CONTINUATION_REPORT.md)
adds opt-in begin/append/status/finalize to the existing callback adapter for a
pristine full prepared source starting at0. This preserves in-process Python
paths, source maps and pending orders. It does **not** expose durable complete
callback restore: native QBTBS001 cannot by itself restore those Python fields
or caller alpha. Nonzero callback stream windows and general durable lifetimes
remain OPEN. Input finalization does not close inventory/actions/outcomes.

[31 native binding](upgrades/q121-16/BAR_STREAM_NATIVE_BINDING_REPORT.md) exposes
QBTBS001 through FullReactiveSessionCore: bounded input lifetime, native driver
projection/cursors, caller1MiB independent from driver4MiB, and root-only restore
without replay. QBTSC003 retains immutable inputs and its combined codec budget.
Both byte routes now refuse nonfinite/signed-invalid readouts and inconsistent
cursor arithmetic before publication. Valid field layouts remain unchanged;
original invalid accepted packets and libraries stay failed evidence. Packet
inspection grants no root/action/restore authority. High-level callback/report
and general durable compositions remain OPEN; no default/release promotion.

Engine-source [bar-input continuation](upgrades/q121-16/OHLC_INPUT_CONTINUATION_REPORT.md)
adds separate QBTBS001 root-bound prepared OHLC/calendar/capacity restoration,
full caller1MiB/owner4MiB budgets and fresh authority without replay. Repeated
restore now restores extended audit bounds together with the market window.
The cold inspector grants no original-root/action authority. This is not in
installed native15 or current Python byte APIs. General durable restoration,
shared bar driver/artifact joins and native margin/async/FX/hedge remain OPEN.

Current opt-in stream driver: [report](upgrades/q121-16/FINANCIAL_STREAM_DRIVER_REPORT.md)
and [ADR29](adr/ADR-Q121-029-financial-stream-driver.md). Exact native15paired
with743core exposes QBTFC002root-only restore, native before-admission chains
and separate caller1MiB/driver4MiB budgets. Two-process funding/correction and
pending partial/cancel controls qualify the named compositions. A chunk result
does not finalize observations; use explicit finalization. General durable
controller/action/margin/FX/hedge compositions remain OPEN. QBTFC001and
FullSessionQBTSC003remain separate. The following28block records prior scope.

Engine-sourceV2 progress: [input stream report](upgrades/q121-16/FINANCIAL_STREAM_CONTINUATION_REPORT.md)
adds a separateQBTFC002envelope bound to the original known root and full packet
SHA, retaining newly appended inputs and pending actor knowledge under fresh
authority. Caller1MiB and owner4MiB have independent byte bounds within32MiB.
This API has direct engine/cross-process controls; native14and existing Python
byte methods do not expose it. Public driver request chains, exact new artifacts
and installed qualification remain OPEN. QBTFC001and FullSessionQBTSC003are
unchanged. A stream cutoff is not financial/observation finalization.

Native14 financial-owner composition: the
[package continuation report](upgrades/q121-16/PACKAGE_ACTION_AUTHORITY_REPORT.md)
qualifies a pending client decision and undelivered fill report across two fresh
processes, preserving2 inherited fills and executing1 exit fill only in the
suffix. It retains the original before-prefix action/request binding. Financial
QBTFC001 remains unchanged; FullSessionQBTSC003 is separate. This is a named
immutable-request continuation, not general append/caller/retention restoration.

Native14usesQBTSC003/quantbt.full_session_checkpoint.v3. The same V1-named
byte methods now expose state_schemaV3. Valid-digestV1/V2packets refuse before
mutation, including snapshots that could contain old invalid AMEND quantities.
Use historical artifacts for historical restoration. See [AMEND report](upgrades/q121-16/EVENT_QUANTITY_AMENDMENT_REPORT.md).
General durable/append restoration remains OPEN.

Native13changes the financial continuation ABI toQBTSC002/
quantbt.full_session_checkpoint.v2 so frozen target units cannot carry the old
requested-lot law into a new owner. The descriptor method and explicit byte API
keep their V1transport names; state_schema now reportsV2. OldQBTSC001bytes refuse
before mutation, even with a valid digest. Restore historical bytes only with
the exact historical artifact. See [quantity report](upgrades/q121-16/REQUESTED_QUANTITY_BOUNDARY_REPORT.md).
General durable/append restoration remains OPEN.

Native12 [capacity closeout](upgrades/q121-16/CAPACITY_CLOSEOUT_REPORT.md)
extends the same immutable-request FullSession state with latched liquidation,
remaining capacity/inventory, actual reductions and paid costs. Native unit
controls restore at first breach or first partial exit without replaying the
prefix. This is a scoped internal continuation proof; static endpoint controls
do not certify general public or arbitrary-append restore. All earlier missing
raw history and unknown prefixes remain explicit. General durable restore stays
OPEN; noCI/release/default promotion.

The [committed-history acceptance report](upgrades/q121-16/COMMITTED_HISTORY_RESTORE_REPORT.md)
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
schema is `quantbt.full_session_checkpoint.v3`, authority is `FullSession`,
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

The current envelope uses `QBTSC003` (historical native13used `QBTSC002`, native12and earlier `QBTSC001`), a bounded typed little-endian body, exact floating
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

The historical native06 contract did not cover the separate financial owner.
The native07b financial contract below supersedes that specific limitation. General product/correction/carry/action/FX/hedge restoration and
arbitrary Python callbacks remain required implementation. Native synthetic
OHLC capacity and declared OHLC/OLHC paths retain their stated assumptions.
Nautilus has its separate owned-stop contract. Frozen V2/V3 reproduction and
ordinary close-target portfolio allocation keep their documented scopes.
No CI/release, default promotion or unrelated arb/orderbook/FFI phase is included.

## Financial feedback owner: native07b

Require descriptor `generic_financial_feedback_owner=true`,
`financial_replay=false`, financial schema
`quantbt.financial_owner_checkpoint.v1`, and
`financial_liquidity_authority_rotation=true` from the qualified native artifact.
Configure observations/callback policy and construct the complete immutable
financial request first. Before dispatch:

```python
session.enable_financial_durable_checkpoints_v1()
# At a committed boundary, including a pending decision:
packet = session.durable_checkpoint_v1("driver.v1", driver_codec.encode(state))
# New process, pristine session built from exactly the same request:
state = driver_codec.decode(fresh.restore_durable_checkpoint_v1(packet, "driver.v1"))
pending = fresh.pending_financial_decision_v1()
if pending is not None:
    fresh.submit_orders(driver.resolve(pending, state))
# Only then continue normal advance_orders().
```

A pending callback already exists; calling advance instead of resolving it can
poison the driver under its existing contract. No implicit advance or settlement
occurs during restore. Completed accounts can return their retained result with
zero new financial work. `financial_continuation_work_v1()` is available only
after completion/failure and separates cumulative, inherited and physical suffix
work. Every restore mints fresh preview and liquidity authority while preserving
logical history/print budgets. Financial packets use QBTFC001, the same32MiB body
limit and explicit1MiB caller bound. A packet named `QBTFR001` has the same layout
plus the lots a protective mandate can no longer close; see
[Protection after an outside close](upgrades/q121-16/migration.md#protection-after-an-outside-close). Corrupt, incompatible, unknown-label, oversized
or poisoned state refuses before target installation.

This requires the same predeclared full horizon; arbitrary append/new data,
general strategy serialization, shared-account hedge/margin and every product
correction/settlement combination remain required separately. Consult the
[financial report](upgrades/q121-16/FINANCIAL_OWNER_RESTORE_REPORT.md) for exact
artifacts, controls, original failures and terminal custody.


The [34native17c candidate](upgrades/q121-16/LIVE_ORDER_RISK_V2_REPORT.md) stabilizes
the V2risk setup's copied frame clock at started_at; reporting-horizon changes
cannot mutate that prior source event. Clean original-root financial lifetimes
restore full1MiBcaller and actual inherited/prefix/suffix debit. Prototype17bV2
roots retain their original producer; do not patch packet bytes or claim a
cross-producer restore. Earlier ordinary V1and bar formats retain their scoped
contracts. Original failed append and locked-book lifetimes stay retained without
invented terminal returns; broad durable outcome/margin/hedge lifetimes stay OPEN.

### Optional financial stream action membership

`NativeFinancialStreamSessionV2` records an optional `outcome_plan` inside its
original admission witness. Restore takes the same original root request and
typed plan, the full trusted checkpoint SHA and the caller codec. The plan is
part of root identity and cannot be supplied for the first time at a suffix.
A returned stream chunk does not qualify closed actions. A finalized stream
joins the retained partition and applies the existing actual obligation rules.
[Stream action report](upgrades/q121-16/STREAM_ACTION_OWNERSHIP_REPORT.md).
