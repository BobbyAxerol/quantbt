# Limited Row-Order Contract And Pure Qualification

**CONTRACT_AND_47_PURE_TESTS_PASS; NATIVE_REPLAY_NOT_RUN.**
Baseline `3e81d98`, branch `feat/v1.2.1-economics-apf`. This completes the
approved source-contract step, not Q121-16.5 or an observed-execution claim.
[Frozen contract](ROW_ORDER_CONTRACT.md), [machine result](row_order_result.json)
and [terminal custody](row_order_terminal.json) distinguish these scopes.

## What Is Now Defined

| Boundary | Actual Behavior | Meaning |
|---|---|---|
| Archive ordering | SHA256/member/local row cursor, exact native decimal tuples | Local reproducibility, not exchange continuity |
| Opening | Wait for first complete snapshot; keep original half-open scoring window | Midnight's missing3 ms is not erased |
| Prefix bootstrap | Separate original snapshot, prefix tail/cutoff and immutable state | Derived lineage, not a provider/account snapshot |
| Availability | Explicit `MODELED_EVENT_TIME_NO_RECEIVE_V1`; received remains null | Model assumption, not historical latency measurement |
| Timestamp ties | Buffer whole group across chunks; forbid intra-group decisions; overflow poisons group | No truncated batch publication |
| Cross-stream | Both declared closure frontiers must reach decision cutoff; no joint matching order inferred | Public trades remain display facts, not own fills |
| Source validity | Internal cursor gaps reject transactionally; inter-segment gaps invalidate until snapshot | Resync does not heal missing history |
| Freshness | Explicit age/gap parameters, inclusive age bound | No stale forward-fill or nearest-future rescue |
| Depth | Exact quantities and distinct known levels; missing evidence stays unknown | No hidden-depth extrapolation or fillability claim |
| Snapshot replacement | Replaces known representation only | No implicit replenishment, queue reset or new liquidity |

The helper lives under `tools/q121_runtime/rowprofile165`, not the public
`quantbt` package. No endpoint, account kernel, Python/Rust bridge, wheel,
default, sampler, Ridge or economic measurement changed. It cannot authorize
native execution or certify source continuity. The helper is a bounded pure
source gate, not another matching/account engine.

## Tests And Independent Oracles

47 unique unittest methods PASS, zero failures/errors/skips and no QuantBT
core/native modules loaded. Registered roster was sealed before discovery;
the actual imported test roster matched it. No previous41 source tests,
parent/package witnesses or financial studies were rerun.

- Exact snapshot/update/delete goldens: bid99x2 -> bid99x1.5; zero ask deletes;
  replacement bid98x4/ask102x5 removes prior levels.
- Opening `[0,180000)` with first snapshot3 preserves3 ms unavailable; no
  earlier view or same-timestamp dependent action; closing endpoint excluded.
- Staleness equality: source10 remains conditionally usable110, stale111
  under fixture age100 ms. Gap10->61 blocks updates until snapshot70 under
  fixture gap50 ms, with invalidation history retained.
- Bootstrap source/time/cursor mismatches reject; malformed groups and
  20,001st known level cannot partially mutate state or silently trim data.
- Timestamp chunks, poisoned overflow, exclusive closure watermarks, future
  mutations and unordered cross-stream interleavings have direct assertions.
- Known quantity400/request401 returns `INSUFFICIENT_DEPTH_EVIDENCE`; exact
  `0.000001+0.000002=3/1000000` uses rational arithmetic. Missing level5 is
  unavailable, not interpolated. These are data support, not order acceptance.
- Copy/pickle view immutability and independent scenario state PASS.
- Added executable/test files and changed sealed bytes reject before imports.
  Synthetic audit-event tests cover socket, process and ctypes denial without
  making actual network/native/process calls. This is not an arbitrary-code
  security sandbox.

[Contract tests](../../../tests/liquidity_q121165/test_row_order_contract.py)
and [frontier/harness tests](../../../tests/liquidity_q121165/test_row_order_frontier.py)
are synthetic and independent of acquired data. They do not assert native
matching, depletion, fee/risk admission, cancel races or guide task/fill support.

## Review And Corrections Before Execution

One read-only reviewer identified six issues in the initial unsealed draft:
post-seal file additions; overflow publishing a partial group; alternate audit
entry points; forgotten exclusive watermarks; internal cursor gap recovery;
trade filtering past a future boundary. All were corrected before the sole
sealed test run, with regression assertions. These were draft-review findings,
not failing native accounts or altered historical receipts. Reviewer closed.

## Reuse Of Existing Source Evidence

The second bounded command reads only previously saved JSON metadata. No book
state was replayed, no new prefix digest fabricated, and no archive decompressed.

| Nov4 UTC Cell | Existing Opening Evidence | Current Disposition |
|---|---|---|
|00:00-00:03 | No snapshot at opening; first source snapshot+3 ms | Wait contract defined; actual replay NOT_RUN |
|12:00-12:03 | Snapshot11:45:00.002, tail11:59:59.962, prefix2,289,030 rows | Existing derived lineage reconciled; actual replay NOT_RUN |

Both closing witnesses remain outside their half-open windows. Both source
cells retain `PARSED_CONDITIONAL_NOT_REPLAY_ADMITTED`. Strict admission remains
0/6; the other four registered cells were not acquired. Source sequence,
historical receive/rules, original HTTP framing and cross-stream venue order
remain unqualified. Modeled availability does not change those facts.

Old source terminal pins were checked at entry. The current README pointer may
advance, but its original hashed bytes are preserved in the new ignored lane;
no runtime/test/input exemption is allowed. Original raw, failure receipts,
scientific notation recovery and every other prior pinned member remain intact.

## Cost And Cleanup

| Command | Status | Guarded Seconds | Peak Sampled Owned RSS |
|---|---|---:|---:|
|47 pure tests |PASS |3.260310 |60,116,992 bytes |
|Existing-metadata readback |PASS |2.997479 |54,382,592 bytes |

The unittest runner reports0.310 seconds; the guarded command includes import,
custody and supervision overhead. Total guarded6.257789 seconds plus a
conservative60-second preparation/closeout allowance is below600 seconds.
This is not an engine or matched native performance benchmark.

Limits: one worker/thread, RSS512 MiB, new scratch32 MiB, new retained4 MiB,
combined one-day/contract evidence32 MiB, raw+scratch512 MiB, disk reserve
5 GiB+512 MiB. Old acquisition/decompression costs remain recorded, not reset.
[Host cleanup](../../maintenance/Q121_16_5_ROW_ORDER_CLEANUP.md) removes only
the registered row-order scratch; raw captures and all receipts stay protected.

## Next Admission, Not Automatic Execution

Prepare a bounded native pilot admission on the two already retained cells:
choose explicit freshness thresholds and modeled versus historical rules,
quote eligibility, book-consumption/replenishment overlay, source-fault handling
and actual task/fill/output budget. Public trades must not become passive-fill
or impact targets. Scope the result as declared-model integration, not strict
sequenced-feed or venue-exact calibration.

Missing L2 must not block independent synthetic parent/package conformance,
but those native cases still require their own admission. No new download,
native pilot, CI/push/release or16.6 was activated by this result.
