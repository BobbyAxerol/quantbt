# Multi-TP: Existing Intrabar Endpoint And Prepared Evaluator

19 November 2026 UTC; baseline `df089b5`.
**RUST_PUBLIC_AND_PREPARED_SCOPED_QUALIFIED / FULL_P0_P1_P3_AND_16.7_16.8_OPEN**.
[Admission](INTRABAR_MULTI_TP_PUBLIC_ADMISSION.md),
[machine evidence](intrabar_multi_tp_public_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[core evidence](INTRABAR_MULTI_TP_CORE_REPORT.md).

## Usable Result

The existing `QuantBTEndpoint.intrabar_bracket_rust()` now accepts an
`IntrabarIntentTape` with an explicit `IntrabarMultiTpPlanV1`. The same tape
works through `prepare_intrabar().run()` and `PreparedIntrabarEvaluator`.
The actual facade, prepared runner and evaluator were executed, not just mocked.
There is no additional endpoint, account engine, PnL ledger or Python per-bar
callback. This is a usable compiled bar-intent route, not whole WFO qualification.

Targets use shared exact `LevelSpecV1`, `QuantitySpecV1` and `RoundingMode`.
Rust resolves their prices and lot quotas from the actual admitted entry.
Shares floor independently from the same Q0; dust remains with the runner.
TP1 does not cancel TP2--4 or runner protection. An open campaign keeps its
frozen levels when later plan rows change. Public audit tables retain exact
`uint64` campaign IDs and target indices; metadata retains final frozen targets,
remaining/runner lots and any explicit liquidation witness. Per-fill residual
lots are not a native field and are not fabricated.

The supported profile is one campaign, full-eligible next-open market entry,
resting limit targets and remaining stop/runner on explicitly modeled OHLC or
OLHC paths. Positive tick/lot grids and explicit `POST_ENTRY_FEE_V1` are required.
Scalar TP and multi-TP cannot coexist. `multi_tp=None` preserves the scalar
request/key shape. The capability `native_intrabar_multi_tp_v1` and schema1
reject unsupported native boundaries before account execution. Python-reference
and Numba routes explicitly reject multi-TP; they are not advertised as equivalent.

## Financial Evidence

Clinical capital is 1,000 unless the quantity/multiplier row says otherwise.
These are hand-computable controls, not alpha profits or independent OOS.
Checks include ordered fills, quantity conservation, fees, turnover, funding,
MTM, liquidation adjustment and actual public projections, not only final equity.

| Control | Actual And Independently Expected |
| --- | --- |
| Long10 at100; TP2 each110/120/130/140; runner2 stop90 | Equity1,180; six fills; TP IDs0--3 then runner exit |
| Mirrored short, favorable-first path | Equity1,180; six fills; same independent target ownership |
| Adverse-first path, long/short | Equity900; full stop before later targets |
| One-way fee0.0004 | Long1,179.128; short1,179.272, using each actual fill notional |
| Request7.9, lot1; request1.9, lot1 | Actual7 gives1 lot/target +runner3, equity1,070; actual1 gives zero-floor targets +runner1, equity990 |
| Tick/lot0.5; request7.9 | Actual7.5, equity1,135; no multiplier/price rescaling |
| Multiplier10, leverage20, fee0.0004 | Equity2,791.28; fee8.72; turnover21,800 |
| Slipped actual entry101; relative distance targets | Frozen111/121/131/141, not110/120/130/140; equity1,198 with residual2 |
| Close funding after TP1 | Charge8 on actual residual8; equity1,012 |
| Opening funding before pending exit | Charge10 before exit; equity990 |
| Funding leaves equity2.5 below MM9.5 | Genuine liquidation; explicit zero-equity adjustment-2.5, not a missing PnL |
| Adverse maintenance crossing before stop90 | Liquidation reference99.7229916897507; actual sell99; post-fill equity810, explicit adjustment-810; terminal0 |
| Same leveraged candle, favorable-first | Targets reduce risk first; equity4,420, no liquidation |
| Solvent long19 exit at open80 before later low40 | Equity618.632 after fees, not false liquidation from the later wick |
| Opening47.6 or40; maintenance0.005/0 | Genuine opening failure still liquidates; no always-exit-first shortcut |
| Capital1,000, leverage1, fee0.0004 | Requested10 rejected before entry/fee; requested9 admitted, complete ladder equity1,049.26 |
| 64 targets, actual130 with two-unit quotas | Equity5,140; all66 fills retained, no old three-fill truncation |

All32 registered native invocations are retained. Twenty-five completed before
an empty-public-table oracle failure; their saved packets were cold-reused,
then only seven unused cases executed. No account was rerun. Four score/compact
versus audit retention comparisons preserve financial facts. One future-plan
mutation preserves the open campaign's fills/paths while changing request identity.
Public equity, accepted positions, fees/funding, final target state and exact
fill provenance match the independently persisted native outputs.

## Source And Artifact Qualification

- 462 Python pure/source tests PASS, with no skips. Their Python source stayed
  unchanged through the later Rust error correction; they were not rerun to
  manufacture extra coverage.
- 201 fresh FFI tests PASS, full unfiltered roster, including20 new named
  multi-TP boundary/error controls. Existing tests also execute tiny synthetic
  state transitions; they are not counted as external clinical accounts.
- 61 domain +677 engine +128 execution nodes are exact source/binary/log
  dependency reuse, not866 freshly run tests.
- Ten current cold-oracle negative tests PASS. Eight earlier fixture PASS and
  its FAIL remain historical, not additional unique current tests.
- Format and architecture PASS; no threshold increase.
- One default native0.4.4 wheel; RECORD, origin, product/capability and32
  zero-account constructor checks PASS. SHA-256:
  `01df308447dd53259ecd40115083443acb8f5ea06b832ac1b608a90742c7e1be`.
- Complete32 native/public saved-output readbacks PASS; zero optimizer/study,
  financial rerun, network, CI or release. This is source core plus exact local
  native wheel, not a final installed core wheel/sdist pair.

## Review Findings And Retained Failures

Independent review found a real failure-boundary defect: a fixed target10 can
be infeasible when actual entry quantizes to9. The uncaptured FFI branch used
`execute()`, turning allocation failure into a Rust panic; capture used checked
execution and returned `ValueError`. Both now call the existing checked path.
The new capture-off/on regression confirms the same `ValueError`; successful
financial math is unchanged. Partial native failure-output custody beyond this
error-type correction remains a broader P3 obligation.

One new test helper initially returned the wrong PyO3 error type and failed
compilation. A later source review fixed its negative tensor's inferred int32
before running units. Four compiler attempts are retained, three successful;
only the final binary's201 tests were executed. This is not four test passes.

The first binary-copy retention command exceeded128MiB and failed its guard.
That overrun is not relabeled PASS. The exact159,798,120-byte, untested copy was
losslessly archived to32,397,811 bytes with original/archive hashes and original
path identity. Later binaries use the same verified archive convention and run
from registered scratch. No content/evidence was dropped or cap raised.

The first clinical oracle incorrectly required `qty` on a legacy zero-fill
table. It now checks zero actual fills, every native fill array empty and exact
ID dtype; nonempty mismatches still fail. A negative-test fixture also shared
its expected/public NumPy buffer, so modifying one modified both. Its buffers
were separated; the FAIL and XML remain. All25 completed financial packets
were reused without execution; no native error or adverse outcome was retried.

## Limits And Next Dependencies

This closes the bounded P1 Rust public transport/evaluator gap, not all P1.
Generic partial parent/TP, rejection/cancel races, venue attached-order rules,
Python/Numba same-contract implementations, broader P0 public/WFO adoption,
Mode4/5/holdout policy continuity and closed-net trade/campaign metrics remain
required. Final terminal quotas are not a full per-fill campaign journal.
OHLC/OLHC is a modeled path, not observed order-book/queue or Binance/OKX
certification. Liquidation's explicit zero-equity adjustment remains a model
convention, not exchange liquidation fidelity.

No speedup, automatic default promotion, sampler/Ridge change or full16.7/16.8
PASS follows. Exact inactive compiler/staging/test scratch is cleaned only after
host ownership review and two full protected hash passes. The machine index
records actual resources, every failed receipt and the lossless archive custody;
observed cleanup bytes are not net task savings.
