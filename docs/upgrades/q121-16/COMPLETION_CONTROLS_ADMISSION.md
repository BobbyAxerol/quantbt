# Packet B - Actual Fixed-Control Admission V2

## Authority And Scope

Under the [continuing execution contract](COMPLETION_EXECUTION_CONTRACT.md),
this is a prospective measured-output admission, not a rewrite of the earlier
static-output certificates. Those certificates and all historical failures stay
unchanged. Arbitrary Python/PyO3 exception graphs do not have a proved finite
universal static bound. They must not be presented as source-closed success.

Use exactly B01--B11 from the sealed fixed-controls manifest SHA256
`a5ccfad2a5b7a754ecf63bf490e2d4b5d6112e555abe5173b5add805d939544c`.
There are eleven account invocations and ten distinct request hashes; the two
identical prefix requests are two ownership/isolation controls, not deduplicated
account calls. No altered recipe, replacement financial run or automatic retry.

## Gates And Output

1. Qualify the new actual-output validator, durable intent/roster, pure negative
   tests, overflow and complete authored packet witnesses. Preserve the old
   synthetic-only validator; do not flip its readiness flags.
2. Fresh-stage exact wheel SHA256
   `6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0`;
   verify RECORD, build pins, source origin, core1.2.1/native0.4.4, API0.4/ABI0.5
   and the twenty-capability surface before any account invocation.
3. Seal the case intent before the native call. Capture native, complete public
   metadata, both observation representations and errors before assertions.
   Keep caps256arrays/256KiBheader/4MiBnative packet,256KiBfinancialJSON and
   2MiBpublicJSON. Source-derived normal-size forecasts are125121Bheader and
   257284Bencoded packet, conditional estimates rather than unconditional bounds.
4. Failure or overflow is retained and stops this roster. A committed owner on a
   late adapter failure is retained through the qualified custody helper; no
   missing wrapper/history is invented and no exception is a financial PASS.
   A capture failure is explicitly UNCERTIFIED, never silently complete.
5. Cold-read and verify the complete saved packet, literal native-currency
   balances/posting chains/positions/realizedPnL/fees/NAV, actual fill clocks,
   retention equivalence, prefix equality and nonempty getter ownership. Reports
   are rendered from the saved account result, never a second account execution.

## Budget And Cleanup

Lane `.maturin/q121-16-6/attempt-001/completion-controls-01`.
One worker and one numeric thread; RSS2GiB, each account120s, source600s,
aggregate command allowance1800s and wall60minutes from the lane's sealed start.
Retained32MiB, scratch128MiB; admission requires5GiB disk reserve plus160MiB
forecast and512MiB RAM available. All costs/failed attempts retained.

Cleanup inventory is only this lane's `scratch/native` and `scratch/pytest`
after host-visible owner checks, source/artifact/packet hashes and lossless
preservation of authored packet witnesses. Do not remove original wheels,
historical lanes, logs, receipts, scientific data, caches or active environments.
This package does not close the long shared-account or730-day audit obligation.
