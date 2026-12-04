# Bounded Public Rust V4 Chronology Qualification

19 November 2026 UTC. Baseline `b535498`. Status:
**SCOPED_PUBLIC_RUST_CONTROLS_QUALIFIED_WITH_COLD_RECOVERY / FULL_P0_OPEN**.
This advances the [approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3)
under [admission](EVENT_CHRONOLOGY_PUBLIC_RUST_ADMISSION.md), not a new research
phase or release. Machine evidence and cleanup:
[index](event_chronology_public_rust_result.json).

## What Changed

- The existing public static and callback routes can explicitly select Rust
  with `ChronologicalOHLCV1`. The existing Rust session remains the only mutable
  account, matching, funding, fee and risk authority. Python adapts actual facts.
- V4 has an experimental, explicit-only workload in the shared product registry.
  It requires typed step, exact order views and actual order-transition journal
  capabilities. Old wheels reject; `auto` does not promote this workload.
- The optional native journal records actual insertion, amend, activation,
  retirement and pre-emission fills. CANCEL_ALL exposes each actual retirement;
  REPLACE exposes both old retirement and new acceptance. No cancellation or fill
  is inferred from requested filters or an empty final book.
- Public quantities, costs, parent/OCO lineage, command dispositions, working
  orders, trigger-versus-fill and liquidation witnesses retain their distinct
  meanings. Anonymous static and callback identities follow their existing,
  different contracts. Committed payloads survive later projection errors.
- Legacy V2/V3 registries, semantics and defaults stay frozen. V4's canonical
  bundle remains `3ce1a8cff2188f13a8f83576d5ea437e561fbae977b565057537032d4aa7d952`.

## Actual Evidence

| Layer | Current Evidence | Scope |
|---|---|---|
| Python source/cold | 314 current nodes plus four exact oracle nodes; architecture/generation/scoped Rust formatting PASS | 318 unique qualified nodes, not a fresh 318-node single suite; earlier 305/308/311 runs are retained, not additional unique cases |
| Rust binaries | Engine 605, execution 67, domain 35, FFI 154; 861 unique nodes PASS | Exact offline binaries and full named roster retained; library fixtures are not public invocations |
| Native artifact | One default release wheel, SHA-256 `9a65614e62f5cfff21ca27dc2a54be84e5d5eba978f1c0a9e434e3cbd36f9a69` | RECORD/origin/product/chronology handshake on isolated native staging with current source core; not an installed core wheel/sdist pair |
| Public accounts | 50 unique attempted invocations, 49 successful runtime returns, one failed adaptation recovered cold | Static/callback, OHLC/OLHC, long/short, four report levels and lifecycle controls; no account replay |
| Cold accounting | All 50 saved accounts qualified; every requested audit certificate checked | Includes the one reconstructed report, explicitly not an additional successful runtime return |

### Financial Controls

Capital 1,000; multiplier 1; leverage 2; maintenance ratio 0.005; one-way fee
0.0004 in the opening-risk matrix. Entry 19 at 100 pays 0.76, leaving 999.24.

| Opening Case | Expected And Observed Terminal Equity | Interpretation |
|---|---:|---|
| Calm open/range/close 100, then exit | 998.48 | Two actual fills and their fees |
| Long open 80, adverse low later | 618.632 | Opening equity 619.24 exceeds maintenance 7.60; negative free initial margin does not bar a valid reducing exit |
| Short open 120, adverse high later | 618.328 | Opening equity 619.24 exceeds maintenance 11.40; same reducing-exit rule |
| Long open 47.6 / short open 151.9 | 0 | Positive equity is below opening maintenance; liquidation must precede ordinary exit |
| Long open 40 / short open 160 | 0 | Genuine opening insolvency still liquidates |

Both paths and both public routes are represented. Additional fee-free controls:
parent entry 95 followed by child fill 116 produces 1,021 (the prior high cannot
fill that child); OCO fills entry/TP only and produces 1,015; funding control
charges 10 on actual pre-close-fill exposure and ends at 990. Opening notional
80 below minimum 90 is rejected despite a later close of 100. Actual replacement,
amend, cancel-all and route-specific anonymous IDs are checked separately.

These are execution/accounting controls, not alpha profitability, liquidity
calibration, sampler superiority, or long-horizon economic evidence.

## Failures And Recovery

1. Account three completed opening liquidation correctly, but the adapter's
   liquidation witness omitted `close_timestamp_ns`; audit projection raised
   KeyError. The full stopped paths, native packet, fills, events and projection
   were saved. The corrected projection includes exact opening/closing clocks.
   Its report was reconstructed from those committed facts and passed independent
   accounting. The original FAIL and failed return remain; no account rerun.
2. The continuation completed all remaining accounts but its final oracle wrongly
   expected anonymous callback IDs to remain None. Existing callback preparation
   assigns `reactive-{effective_bar}-{seq}`; static requests preserve None. Only
   the oracle changed, with four positive/negative pure witnesses. All packets
   were cold-audited; the original continuation FAIL remains.
3. Earlier prospective source corrections retained payload before each getter and
   distinguished anonymous order rejection from command rejection. Their source
   passes/costs remain. They did not trigger native rebuild or financial retry.

## Remaining Required Work

- This static Rust route is a declared per-bar session correctness path, with no
  Python strategy callback for a static tape; it is not a batched speed certificate.
- Complete the advertised compiled Numba/batched/IR paths or their explicit
  capability boundaries, multi-symbol/public prepared/reset/export/future-mutation
  matrix and Mode4/5/holdout policy continuity. The open-100/later-adverse original
  counterexample shape retains its earlier raw/Python evidence; it was not an
  additional named public control in this fifty-case roster.
- Complete P1 multi-TP integration, P2 effective-dated venue translation, P3
  closed-outcome/default reporting and the disclosed legacy CountOnly terminal
  rejection-report issue. Do not substitute bar win rate for closed net outcomes.
- V4 here remains gross-cross/netting, last-risk, explicit modeled OHLC/OLHC,
  full-eligible quantity and modeled close funding. No observed path/queue,
  arbitrary funding clocks, isolated/hedge or exchange-native bracket claim.
- Full P0, remaining 16.7 performance/work/resource gates and 16.8 final artifacts,
  installed consumers/docs/coverage/handoff remain open. No optimizer/study rerun,
  CI, push, tag, publication, release or default promotion occurred.
