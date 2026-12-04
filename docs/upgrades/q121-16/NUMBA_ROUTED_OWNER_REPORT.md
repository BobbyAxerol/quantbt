# Routed Numba Owner And Sustained Reuse

17 November 2026 UTC. **SCOPED_ROUTED_FINANCE_AND_REUSE_PASS; Q121-16.7 OPEN**.
[Admission](NUMBA_ROUTED_OWNER_ADMISSION.md),
[forecast successor](NUMBA_ROUTED_FORECAST_SUCCESSOR.md),
[machine index](numba_routed_owner_result.json),
[cleanup](../../maintenance/Q121_16_7_NUMBA_ROUTED_OWNER_CLEANUP.md).
Baseline `85fc46a`; no production, accounting, sampler, default or native changes.

## Executed Scope

The original seven-method roster was preserved, not replaced with an easier
linear approximation. Six executable methods delegate to the same existing
Numba units owner; the seventh has an explicit account-profile guard.

| Public Route | Financial Control | Result |
|---|---|---|
| Target units | One contract roundtrip | Fee 0.2, final NAV 999.8 |
| Basis | +1/-1 contracts | Fee 0.4, final NAV 999.6 |
| Stat-pair | +1/-1 contracts, frozen ratios | Fee 0.4, final NAV 999.6 |
| Calendar | +1/-1 linear contracts, pre-expiry | Fee 0.4, final NAV 999.6 |
| Funding package | +1/-1; funding explicitly off | Fee 0.4, final NAV 999.6 |
| Index basket | +1/-0.5/-0.5 contracts | Fee 0.4, final NAV 999.6 |
| Spot-perp cash-carry | Valid spot leg rejected before kernel | BLOCKED: `ARBITRAGE_NATIVE_CURRENCY_REQUIRED` |

All controls use eight hourly bars, constant price 100, opening capital 1,000,
leverage 5, maintenance ratio 0.005, multiplier 1 and one-way fee 0.001. Two
predeclared entry/exit schedules have the same roundtrip economics. These are
tiny accounting and lifecycle witnesses, not profitable strategies, a live
funding study or venue-calibrated cash-carry evidence.

**1,022 public requests** comprise 876 actual financial invocations and 146
registered preflight rejections. Pilot: 12 financial calls plus two rejections,
with complete raw/public capture-off/on bit parity. Soak: one persistent backend,
144 cycles, seven requests per cycle; 864 independent fresh accounts and 144
rejections. No optimizer, fit, native execution/build or financial retry.

The valid cash-carry spec was not rewritten to remove spot. Its required native
currency/account semantics are not supplied by this legacy linear wrapper. The
146 guard witnesses are not financial PASSs or zero-valued account outcomes.

## Accounting, Output And Work

All twelve raw tuple members, attribution, fees, turnover, positions, IM/MM,
liquidation and rejection fields have independent literal goldens. Full public
objects retain every dataclass and metadata field, including plans, leg/package
PnL, spreads, beta drift and carry eligibility. Cold verification reopens every
packet; no ledger/field is dropped to reduce retained size. Lossless gzip keeps
the same decoded output caps and complete typed readback.

At cycles 16/32/64/96, six methods each deliberately raise after their one kernel
has returned and its financial packet is durable: **24 expected report faults**.
They keep committed finance/work and the original exception, produce no fake
success report, and are followed by fresh-equivalent accounts. Six escaped
first-cycle public/work snapshots remain exact through later calls and backend
release. These checks do not certify active cancellation or other owner types.

| Captured Physical Quantity | Observed |
|---|---:|
| Account starts / opening writes | 870 / 870 |
| Completed executable steps, excluding opening | 6,090 |
| Submitted target changes / committed fills | 3,480 / 3,480 |
| Uncaptured financial owners | 6, counters unavailable |

Callbacks and Rust execution-FFI are NOT_APPLICABLE/null, not measured zeros.
Raw `scored_bars` remains unavailable. The existing versioned Numba ledger can
join the manually declared literal input-factory and physical task using its
explicit executable-grid mapping; that is not daily-NAV support, an
opening-inclusive Rust counter, automatic WFO lineage or a general alpha fit.
Final publication independently reconciles those saved manual ledgers.

## Resources And Failures

Final source/cold suite: **63 PASS**, architecture and fresh zero-account origin
checks PASS. Earlier 62-test receipt is preserved, not counted as 62 additional
distinct current tests. Independent pre-seal review fixed command/action binding,
post-finance failure custody, descendant measurements and initial FD/thread
release comparison; negative tests cover the first two.

One nonfinancial forecast FAIL remains. Its internal 840-second condition held
an 888.731-second conservative estimate despite the admitted 900-second command
cap. A prospective successor retained the formula, multiplier, all costs,
1,800-second total and original hard stop; it did not rerun the pilot or loosen
accounting/output/resource gates. The actual soak took 310.474477136 seconds,
not a matched performance sample or a speedup comparison.

Process-tree RSS over cycles 64/96/128/144 ranged by 3,219,456 bytes against an
11,875,737.6-byte bound; fitted slope 36,369.356 bytes/cycle against 65,536.
FDs stayed 5, threads 1, no descendants; initial and after-release counts match.
RSS rose from 180,486,144 before JIT to 240,734,208 after release. This disclosed
initialization/allocator footprint is not zero memory cost. Explicit ordinary
GC occurs once per cycle; no allocator trimming. Only one backend lifetime is
qualified by this soak, not every persistent/native/process lifetime.

Guarded commands total 420.415711544 seconds including the failed forecast and
full cold verification. Sampled owned peak RSS 306,454,528 bytes; scratch peak
1,187,840 bytes. Host cleanup: 163 PIDs, 61,393 protected files, one authorized
plan transition; 17 inactive files and eight internal pytest links removed
without following. Scratch zero; observed free delta +1,286,144 bytes. Final
free 5,895,077,888 bytes / 5,875,309 inodes; retained 49,324,032 bytes before
publication within 96 MiB. Cleanup took 16.370478181 seconds.

Historical prefix receipts misname their request count `financial_calls`.
They are retained unchanged. Publication emits a cold reconciliation from
actual saved raw/execution evidence, separating requests, accounts and guard
rejections for every prefix. Final counts above do not use the mislabeled field.

## Remaining Obligations

The public `arbitrage_support_matrix` still advertises generic cash-carry support
without this account-profile restriction. This concrete capability-metadata gap
must be reconciled before final release; correct rejection does not excuse a
misleading support row. No spot/account workaround is introduced here.

Full automatic WFO joins, other RC01-RC12 owner lifetimes, portfolio/native/
process cancellation and sustained reuse, strict Mode1/affected matched
performance, and final-source installed artifacts remain mandatory. The
current native wheel may be reused only after unchanged-input/exact-identity
checks; a current core wheel/sdist still needs final qualification. No whole
phase, broad economic edge, CI, push or release claim is made.
