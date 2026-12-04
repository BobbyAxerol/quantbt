# Q121-16.6 - FX Reference And Native Schedule Admission

## Disposition

**INPUT_SOURCE_PASS_WITH_GAPS / JOINT_EXECUTION_HELD.** This continuation
executes the separately approved F0 and F1, admits retained native schedule
projections, and adds source-only matched USD funding inputs. It does not
execute a financial account, conversion, optimizer, build or render, and does
not advance Q121-16.7. Earlier [98-parent comparison-source qualification](PACKET_B_SOURCE_REPORT.md)
is unchanged, not a count of these new tests.

Authorities: [phase16.6](../../../upgrade/implement.md#q121-16-6),
[FX admission](PACKET_B_FX_ACQUISITION_ADMISSION.md),
[exact F1 request manifest](packet_b_fx_f1_plan.json), and
[composition gates](PACKET_B_COMPOSITION_AND_NEXT_ADMISSION.md).
Machine-readable facts: [result](packet_b_fx_input_result.json).

## F0: Source Identity And Boundary Samples

Five of eight allowed HTTPS requests were spent, including one retained 308.
No automatic redirect or retry: the same-host Location was fetched as its own
third request. Total response bodies 448,469 B; identity encoding means decoded
bytes equal body bytes. Metadata/boundary work closed in 89.93 seconds, below
300 seconds. Source evidence is under
`.maturin/q121-16-6/attempt-001/packet-b-fx-f0-01`.

The official product response binds base USDT / quote USD, not a peg. The
[official candle documentation](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles)
states bucket-start timestamps, six detailed response fields, hourly
granularity and a maximum 300 candles/request. Its introductory shorthand omits
volume; the detailed response list and actual six-element arrays agree. It
also warns that no-tick intervals may have no candle and responses may include
earlier buckets. Two five-bucket samples cover the requested boundary areas;
they alone never established full-history coverage or the original listing date.

Actual capture timestamps are retained independently of server HTTP Date,
which was earlier than capture. Neither Date nor current documentation
Last-Modified is treated as a historical publication/receipt clock.

## F1: Actual Coverage, Not Invented Continuity

The owner separately approved 61 requests, 16 MiB retained, 64 MiB scratch,
900 seconds and RSS512 MiB, with modeled completed-candle +1 ms availability
and two-hour maximum age measured from candle end.

| Measurement | Actual |
| --- | ---: |
| Requests / retries / native accounts | 61 / 0 / 0 |
| Wall / response bodies | 42.30 s / 942,123 B |
| Valid / expected hourly buckets | 17,518 / 17,522 |
| Identical overlap rows / conflicts | 60 / 0 |
| Raw out-of-scope endpoint rows retained | 1 |
| Capture peak RSS | 61,857,792 B |

Range is 2021-12-31 22:00 through 2024-01-01 00:00 UTC, right-open, including
opening support. Missing bucket starts are **2023-03-04 18:00, 19:00, 20:00,
21:00 UTC**. All raw rows, exact decimals, request intents, headers, timestamps
and hashes remain. No interpolation, replacement source, assumed parity or
new retry was used. Pack SHA256:
`e329b3b1ad48879d4ce721db33578b9fac0ad8f8c0f6e116d8e1bbf4cdeaa3cc`.

Profile is `REAL_REFERENCE_PRICES_WITH_MODELED_AVAILABILITY`, reviewed/
retrospective, **not historical publication proof, executable FX quotes or
venue-calibrated conversion**. The pack is not a standalone public evidence
bundle or an installed-facade certificate.

## Canonical FX Guard Check

Cold admission verifies registration plan/source/worker pins; every planned
URL, intent, ordinal, reservation, complete response, length and hash; raw versus
normalized rates/gaps; and the real existing `FXView` against an independent
as-of calculation. Source package initializers alone are bypassed, not actual
functions. Future-price mutation cannot change the earlier result.

| Requested grid, UTC | Support | Unavailable |
| --- | ---: | --- |
| Daily, opening plus730 day closes | 731/731 | None |
| Hourly, facts received exactly at the hour | 17,518/17,521 | Mar4 21:00,22:00,23:00 |
| Hourly, facts received at hour +1 ms | 17,519/17,521 | Mar4 21:00,22:00 |

Daily support is sufficient for these **FX reference checkpoints**, not proof
that all intraday decisions/risk/funding have valid FX. Actual coordinator
consumption times must still be joined; stale observations remain invalid and
cannot be refreshed by renaming a timestamp. Reverse USD-to-USDT native risk
valuation must be explicit, not the same rate reused in the wrong direction.

Independent source review found assertion-only guards, incomplete captured-
provenance reconciliation and missing rejection of an errored capture summary.
These were fixed with explicit exceptions and negative tests. Earlier cold
receipts/source are retained; `cold-admission-v3.json` is current. No account
or HTTP request was rerun. Current cold qualifier peak RSS71,323,648 B.

## Reused Native Schedules

Both original reports have bounded uncompressed native projections. Their
hashes match retained cleanup pins. Extraction selects only
`payload.rows[*].policies.native`, never applied/meta winners or outcomes.
The first24 of28 monthly rows per source cover 2022--2023: **48 schedules**,
with params identities, origin/task/revision, windows and cutoff/seal/action
clocks cross-checked against original origin metadata. No compressed archive
payload was decoded and no optimizer reran.

Original selection cutoff is 00:00; `forward_start` is the first permitted
action at01:00. The first extractor incorrectly equated those clocks and
failed before emitting a schedule. Its source/failure transcription remains
under `packet-b-native-schedules-01`. The corrected source-specific check and
negative test produced `packet-b-native-schedules-02/schedules.json` without
changing either source report, clock or economic outcome.

Rights remain `EXPLORATORY_REVIEWED_RETROSPECTIVE_ONLY_NOT_BACKDATABLE`.
Report-projection/native identity linkage is qualified; full restored archive
task cross-check and complete output-witness import remain unverified. These
are historical replay inputs, not new deployment authority.

## USD Funding Source And Outstanding Execution

The owner approved matched USD reserves for cash/new arms: one account opens
with20,000USDT/0USD; an explicit modeled conversion consumes at most1,000 or
2,000USDT, using the existing request/accept/payment lifecycle. No implicit peg,
extra USD capital, borrowed USD or automatic capacity refill is permitted.
The [funding amendment](PACKET_B_FUNDING_AND_TA_CONTRACT.md) separates available
USD from locked input/receivables and records the changed cash-control mandate.

`apf166_funding.py` lowers only immutable native `CarryEvent` inputs. Exact
fixture arithmetic supplies the declared payment amount; only future native
acceptance/postings can establish cash/account truth. Fifteen source tests cover
matched arms, non-parity conversion, partial/unpaid input, stable identities,
finite capacity, future/stale/malformed quotes and overpayment.

The actual coordinator, TA bridge, full writer/pilot and five joint accounts
are still unexecuted. TA's old unquantized float contract is not automatically
equivalent to integer-lot/tick financial brackets; the owner has been asked to
choose an explicit quantized research variant or retain lossless-adapter HOLD.
No public default, WFO guard, native implementation or accounting was changed.

## Verification And Custody

Final combined source suite: **74 current parentPASS** (24probe,11history,
15provenance,9schedule,15funding); prior overlapping iterations are not added
as independent evidence. Final measured child peak87,965,696B; JUnit reports
1.11seconds, not a whole-workload timing claim. The earlier70-parent run and
its measured1.43second wrapper remain historical. Architecture, documentation
links, final resource totals and host cleanup are recorded in
[the round cleanup receipt](../../maintenance/Q121_16_6_FX_INPUT_CLEANUP.md).
All historical errors and raw evidence remain. No CI, push or release.
