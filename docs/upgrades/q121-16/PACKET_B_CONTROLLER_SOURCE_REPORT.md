# Packet B Controller Source And Cold Qualification

14 November 2026. **SOURCE_COLD_PASS / COMPILED_NATIVE_NOT_QUALIFIED**.
This is an intermediate Q121-16.6 receipt, not phase exit or runtime authority.
The [source admission](PACKET_B_GRID_SOURCE_ADMISSION.md) and
[approved controller contract](PACKET_B_NATIVE_TA_BRIDGE_PROPOSAL.md) govern it.

## Approved Economics And Units

- One native account/ledger. No added Python balances, inferred fills or summed
  standalone equity curves. Carry callback and native TA use disjoint IDs.
- TA is an opt-in modeled USD-settled instrument, multiplier one USD per
  ETHUSDT-index point; not observed ETH/USD and not an assumed stablecoin peg.
- Tick 0.01/index point, lot 0.001 ETH-equivalent. Exact input rounding rejects
  invalid/collapsed levels; position and entry basis come from native fills.
- Entry/reversal acts at the next permitted open, start+2 ms. Completed range
  acts at end+1 ms, stop-first, never backdated. Funding keeps its own clock.
  Quantization and this modeled timing are separate economic differences.
- USD conversion must actually pay before spending. The approved FX reference
  retains its gaps/staleness; no hidden USD top-up or peg.

## Source Implemented

Versioned `financial_ohlc_controller_v1` extends typed carry events with
configure/open/range inputs. Unknown/unsupported capability fails before
mutation. The source controller uses existing orders, matching, risk and
financial commits; partial reversals cannot open the opposite side before flat.
It retains residual commitments and terminal exposure. The native report getter
returns fresh controller/audit dictionaries; public metadata labels the product
and timing as modeled. Legacy defaults remain unchanged. Financial WFO rejects
this separately admitted APF-controller profile explicitly.

Protection starts from the native f64 average-entry shortest-decimal boundary,
then checked rational tick projection. This is not exact rational fill VWAP.
Requested audit above the forecast limit of 16,384 rows rejects before mutation.
The long 730D full-audit forecast exceeds that limit and remains HELD; neither
audit omission nor a cap increase has been approved to make long replay pass.

## Actual Qualification

| Evidence | Result and scope |
| --- | --- |
| First grid/FX/coordinator/visual tranche | 128 Python parents PASS; historical receipt and commit `41ee5c0` retained. |
| Final controller/transport/report tranche | 322 Python parents PASS, 3.95 s pytest; guarded command 5.285911 s, peak owned RSS 148,099,072 B. This roster reruns some earlier parents: do not add 128+322 as distinct tests. |
| Architecture | PASS; guarded command 1.065873 s. |
| Rust syntax | Seven new module files parse with rustfmt, 0.123887 s; NOT typechecking, compilation or Rust test execution. |
| Rust test source | Nine literal controller tests authored; NOT RUN. |
| New native/account/optimizer/build/HTTP/render | Zero. |

Receipts are under
`.maturin/q121-16-6/attempt-001/packet-b-grid-source-02/`:
`entry.json`, `commands/pure/{receipt.json,command.log}`, JUnit/node manifests,
`rust-syntax.json`, `commands/architecture/receipt.json`, and `host-cleanup.json`.
The separate first-tranche receipts are unchanged. Existing native wheel
`d1ef6d3d5656f08d70b2e58174a97e973694793d516799c416cd8c4f496b2eb7`
does not certify or provide the new controller capability.

## Retained Visual Inputs

Cold decoding verifies full member hashes and typed immutable buffers for
account, calendar-financial and populated WFO outputs; no account, metric or
renderer is invoked. The saved `retained-visual-plan.json` contains 58 figures /
174 PNG/SVG/PDF exports across desktop/mobile and light/dark. Financial views
require 9 desktop or 11 mobile pages; WFO 3/4, account 1/1. This exceeds the old
24-figure plan, not a measured rendering overflow. Actual input roles intrabar,
arbitrage legs and options still need mapped witnesses. Terminal financial
facts are not a NAV history; missing R/Q/continuous scope is not invented.

## Cleanup And Remaining Work

Final host cleanup checked 171 PIDs, zero busy owners and 2,340 unchanged
protected files; removed 543 synthetic files and unlinked 23 scratch-contained
pytest/test symlinks without following them. Allocated file bytes removed:
3,260,416; observed free delta 3,186,688. Cumulative grid scratch is zero;
retained is 7,061,504 B; free disk 10,755,076,096 B. The first tranche separately
removed the same allocated amount; these are two distinct scratch inventories.
No environment, raw source, artifact, market data or evidence was deleted.

Next: separately admitted Rust compile/tests and exact-wheel qualification;
then bounded actual accounting/ownership/prefix controls, a lossless long-output
solution and five joint replay admissions. Remaining visual rendering needs its
own revised inventory/budget. No Q121-16.7, CI, push or release is activated.
