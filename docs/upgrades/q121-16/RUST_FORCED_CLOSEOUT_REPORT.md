# Native actual closeout and committed command ingress

26 November 2026 UTC. [Admission](RUST_FORCED_CLOSEOUT_ADMISSION.md),
[structured result](rust_forced_closeout_result.json) and
`rust-forced-closeout-12/closure/final-validation.json` define this checkpoint.
The named terminal custody is required before exit. CI, release, push and
default promotion were not run. Whole requested completion remains false.

## Implemented behavior

The existing Rust FullSession now supports opt-in `LiquidationCloseoutV1`
on declared V4/V5 full-quantity linear-perpetual paths. Ordinary and mandatory
fills share one account commit. Native system PLACE/FILL facts close actual
owner inventory at the current modeled quote with the configured slippage,
ordinary execution fee and separate additional liquidation fee. Pending work
retires before closeout. Positive cash remains after the account halts.
Negative post-closeout cash receives a separate limited-liability credit;
that credit does not become trade PnL or a win.

An exact native descriptor negotiates the new opt-in step/outcome schemas.
Detached native facts bind actual fills, costs, quantity rules, clocks,
market/policy identity, account paths and the forced-order witness. Passive
bar/episode reduction supplies automatic outcomes; it does not replay an
account or infer trades from equity. Existing default non-fill termination
and the canonical legacy registry remain frozen.

The same owner is used by static orders, chronological callback strategies
and `PortfolioConditionalV1`. Margin comparisons support explicit Python
or current qualified Rust: separate physical accounts for isolated strategies,
one pooled NETTING owner for cross. Comparisons share immutable inputs and
execute serially. The margin-plan API remains a static-order interface.

## Defects and retained failures

The actual V5 callback/funding control exposed a transport error: core Rust
committed the correct closeout and cash60, but funding liquidation prevented
the close input batch from reaching command admission. The adapter required
dispositions for that batch and raised an error. A new committed native
ingress witness now supplies bar, submitted count and completion authority.
It also covers V4/V5 path liquidation and pending-target preemption; phase
names or missing rows are not used to guess completion. V5 and actual
closeout require its exact descriptor before account construction. New V4
owners use it too. Default typed step/order-view schemas are unchanged.

The incomplete original retains native facts, forced witness and available
owner scalar/array prefixes. Its native frontier is bar2; its adapter frontier
is bar1. It cannot acquire full four-bar outcomes. Only this incomplete
invocation was retried after native05b/source qualification; the successor
returns all four marks, funding110, closeout fees20 and final cash60.

During the extension, the shared outcome reducer still had a Python-only
closeout guard. The original Rust long return already had correct fills and
cash72; its reporting failure was corrected using that saved return. A Python
origin harness wrongly required a native import and was likewise corrected
cold. Neither completed account was rerun. Two legacy reduce-only tests also
failed at the original checkpoint: exact471-file baseline reproduced both.
Their stale assertions expected next-bar retirement; existing production
already canceled leaves immediately on flat inventory and retained quantity7
in terminal facts. Only those assertions changed. Compiler, fixture, staging
and original runtime FAILs remain in the work ledger; they are not PASS receipts.

## Current evidence

| Gate | Qualified evidence |
|---|---|
| P0 request/clock/authority | 2071 pure nodes on source and each current installed target; strict descriptor, bar/count, owner/scope, malformed facts and incomplete-prefix refusals |
| P1 matching/lifecycle | 49 complete endpoint returns; 146 accepted fills; callback suppression after liquidation, pending retirement, default/strategy owners, limit entry and owned TP/SL |
| P2 accounting | Literal every-fill, fee, funding, position/equity and independent audit checks; actual isolated/cross comparison owners; separate debt credit |
| P3 outcomes/artifacts/custody | Complete native-fact/episode joins, source-exact wheel/sdist, both installed consumers, full inherited/current cold readback; named terminal host cleanup required |

Native regression passes941 engine and166 execution tests. The native source
successor adds observed ingress state and transport only; removing those exact
additions restores the earlier chronology source byte for byte. Matcher,
funding, costs, actual fill commit and owner attribution are unchanged between
the two native producer generations. See the sealed native financial source
join; successful original accounts are reused, not replayed for receipts.

| Literal account | Actual exit | Closed trade net | Account result |
|---|---:|---:|---:|
| Long200, entry10@100 | 10@90; fees18 | -128 | 72 |
| Short220, entry10@100 | 10@110; fees22 | -132 | 88 |
| Slippage210.1, entry10@101 | 10@89.1; fees17.82 | -146.92 | 63.18 |
| Gap200, entry10@100 | 10@40; fees8 | -618 | 0; separate credit418 |
| V5 funding200 | Funding110, exit10@100; fees20 | -140 | 60 |
| Two strategy lots5+5 | Each exits5@90; fees9 each | -64 each owner | 72 total |
| Conditional portfolio limit | Entry99 then TP103.95 on OLHC | 2.9205 | 1002.9205 |

The work census is50 endpoint invocations,49 complete returns,75 accepted
physical owners and one retained incomplete owner. Four independent actual
Nautilus1.230.0 accounts add10 fills; total actual financial owners80 and
actual fills158 including the failed prefix. Native unit fixtures are not
miscounted as public accounts. Successful financial replays:0.

Nautilus independently checks supplied executable prices, quantities,
commissions and final native wallets72/88/63.18/72. These are synthetic numeric
quote-unit controls; they do not assert USD-USDT conversion equivalence.
They do not certify QuantBT's risk trigger, slippage discovery, funding,
insolvency law or general native margin. Its MARGIN account label is not an oracle
for those features.

Both current consumers read all409 inherited original paths and every retained
current complete return/prefix, including actual reference/Numba/intrabar,
native event, correction/funding, native stop and portfolio evidence. Negative
originals keep their status. No financial account or native owner is created
by cold readback. Exact current packet counts and hashes are in the result.

## Exact local composition

- Core707 sources, wheel and sdist-derived wheel:
  `c2b6a7804bb19f41c224c326a11850c01243bce302c7e9b6d18ecdc7eb96b42f`.
- Sdist: `52938650e9d274252fa983987239b70f29b7c3d9b5c22162a5353d7fc3560800`.
- Native05b wheel: `9ae55f9a63a5c8aeb88eeaa44fc324c291b87cc6c3c2add179a153b0736d6b1a`.
- Native ELF: `a51fe62254ef65c5b271166585d88d38971b7003f43aaf80a766769f3ff29d34`.

Core1.2.1/native0.4.4 versions remain; exact descriptors and distribution hashes
identify this additive local capability. A version string alone is insufficient.
These Linux CPython3.12 development artifacts are not a release or remote
portability qualification. Current isolated consumers are retained; reviewed
superseded11/source-native sites and this lane's scratch may retire only after
host PID/FD/maps review and two full inherited hash reads. Exact distributions,
sources, all FAILs/originals, offline dependencies,06wheel-native04 dependency
and the protected compressed Codex recovery archive remain.

## Remaining required work

This checkpoint does not close imported-owner/product/corrected-cost outcome
generality, durable whole-account restore, arbitrary native partial-liquidity
liquidation, async settlement/action authority, multi-currency FX or dual-sided
hedge/margin accounts. Nautilus stays its separate opt-in owned-stop profile.
Strategy inventory is not an independent physical hedge account. Ordinary
portfolio close-target allocation retains its own declared execution model.
Legacy V2/V3 results stay reproducible; new checks use explicit V4/V5 and do not
retroactively certify legacy assumptions. OHLC/OLHC remain declared modeled
paths, never recovered observed tick order. Continue implementation of the
remaining groups before arb/orderbook/FFI; no scope reduction or whole-program
PASS is authorized by this finite acceptance.
