# P0 Rust Account-Owner Chronology Admission

18 November 2026 UTC, baseline `27be8aa`. Continue the owner-approved
[P0--P3 amendment](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide 13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[test plan](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [completion authority](COMPLETION_EXECUTION_CONTRACT.md).

## Registered Contract

Integrate explicit modeled OHLC/OLHC into existing Rust `FullSession`; reuse its
command admission, order arena, parent facts, matching, fees and position owner.
Refactor shared phase functions without a second lifecycle or account. Legacy
V2/V3 code IDs, defaults, registry and execution results remain frozen. V4 is
configured only with a complete typed opening/calendar/path profile, finite
minimum-notional vector and default full-quantity cost model. Do not expose a
new PyO3 capability or allow current wheels to accept V4 yet.

At opening: mark actual carried inventory, expire due orders, test real MM,
apply eligible commands and match. Negative free IM alone must not block a
solvent reduce-only exit. Walk joint linear path segments by the first order
or maintenance crossing, risk first at ties; no child sees a consumed extremum.
At closing: price-arrival risk precedes expiry, funding, funding-risk and final
point matching. Only close settlement is supported in this profile. First bar
is the opening observation; no order execution. Trigger is not fill.

Minimum notional uses actual eligible execution price, never future close.
For V4 native commands, expiry input is explicit UTC nanoseconds at a declared
opening/closing boundary (legacy expiry remains a bar index). Map that boundary
to the existing timing index while retaining the exact clock on the order.
Reject unsupported clocks, cost models, malformed market/envelopes, settings
after start, or shape mismatches before mutation. Pre-command projection must
return opening state, not a future close or settlement. Reset, bar rollback and
committed checkpoint restore preserve profile identity and phase state.

Retain chronological phase spans, trigger events, funding and a pre-zero
liquidation witness through a bounded current-step sidecar, independent of
optional fill/event retention. No fabricated liquidation fill or exchange fee.
FFI/output codecs, compiled Numba, public native parity and WFO remain required;
Rust library-unit proof alone cannot close P0 or advertise those routes.

## Expected Tests And Execution

Original eight solvent wick/gap cases across long/short and OHLC/OLHC; genuine
under-MM/insolvent open; future-close admission mutation; fill-price minima;
stop-limit triggered-unfilled; child suffix; funding/expiry ties; post-fill
risk; joint-symbol risk; default legacy regression; score/detail parity;
projection/cache; rollback/reset/checkpoint and incompatible restore rejection.
Expected money comes from independent arithmetic and retained Python results,
not inferred from Rust terminal equity. Preserve all unit logs/failures.

One source/build/test worker and one numeric thread; disjoint source agents
only. Fresh 3 hours from 23:15:38 UTC; source commands <=600 seconds cumulatively,
offline Rust producer/test commands <=1,800 seconds, <=900 per build/120 per
unit command. Source RSS <=512 MiB, compiler/tests <=2 GiB; RAM available
>=512 MiB, retained <=96 MiB plus 8 MiB publication, scratch <=2 GiB, disk
reserve >=5 GiB plus 2,152 MiB whole forecast. No wheel producer, Python
financial account, JIT, optimizer, network, CI or release in this lane.

Save exact source preimages before edits. Seal after writers close; compile
offline and retain exact unit binaries, list named tests then execute once.
On failure preserve output/debit, diagnose and register a narrow successor;
reuse only unchanged valid nodes. Host ownership and two protected hash
readbacks precede deleting only this lane's inactive compiler/test scratch.
Publish scope, remaining obligations and cleanup receipt, then commit locally.
