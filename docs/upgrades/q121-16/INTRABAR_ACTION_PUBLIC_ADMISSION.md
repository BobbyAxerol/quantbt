# Intrabar Action Public Controls Admission

21 November 2026; baseline `514ed95`. Continuing approved P0--P3/EXM04--05
under16.7. Reuse the [qualified native wheel](INTRABAR_ACTION_NATIVE_REPORT.md),
not a new build. These are six tiny deterministic financial controls, not an
optimizer/research study or a claim of real-market economics.

## Frozen Recipe And Independent Amounts

Reuse existing public MTP intent construction and endpoint parameter forwarding.
Account1000USD, leverage2, MM0.005, one symbol ETH with modeled USD/index-point
prices, multiplier1, quantity10, tick/lot1, volume1000, zero slippage;
POST_ENTRY_FEE_V1, full-eligible next-open, no terminal flatten. Entry signal
bar0, actual fill bar1open100. Four targets each2units; runner2. Long targets
110/120/130/140 and stop90, short90/80/70/60 and stop110. Close-labelled hourly
UTC calendar2022-01-01; no FX or observed venue fidelity implied.

Let F=[100,100,100,100]. All arrays below are explicit O/H/L/C.

| Case | Bars / Path | Fee / Funding | Final Equity | Gross / Net Action Record | Closed / Wins |
|---|---|---|---|---|---|
|long-ladder|F,[100,145,85,100];OHLC|0.0004 /0|1179.128|180/179.128|1/1|
|long-partial-stop|F,[100,115,85,100];OHLC|0.0004 /0|939.224|-60/-60.776|1/0|
|long-stop-first|same;OLHC|0.0004 /0|899.240|-100/-100.760|1/0|
|open-runner|F,[100,115,95,100];OHLC|0 /funding+0.01 at bar1close|1012|20/12 realized;8units open|0/0,win rate null|
|short-gap-favorable|F,F,[85,115,55,100];OLHC|0.0004 /0|1179.272|180/179.272|1/1|
|short-gap-adverse|same;OHLC|0.0004 /0|939.176|-60/-60.824|1/0|

Long fees respectively0.872/0.776/0.760; open-runner funding8. Short fees
0.728/0.824. Both short-gap policies first fill2atTP90 at open, before later
high/low legs; conservative TP-gap pricing does not improve this fill to85.
Favorable thenfills2at80/70/60 andrunner2at110; adverse stops8at110.
Open runner is not a closed loss and remains excluded from closed win rate.

Two rows reuse old exact recipe/amounts on the changed producer; four are new
bounded extensions, including the genuinely missing mirrored short carried-gap.
No completed optimizer, long account, long carried-gap or resource soak rerun.

## Gated Implementation And Evidence

Capture genuine status/contract preimages before editing; pin complete SDK/Rust/
tests, old fixture/forwarding bodies, artifact/build seal and all harness inputs.
Source-only arithmetic/oracle/failure-custody negatives plus architecture PASS
first. Fresh-stage exact25853558wheel, verify RECORD/hash/origin/API/ABI and
new capability. Zero-account preparation must admit all six public calls before
any account. Each case is create-only, debit before execute, at most one execute;
save full raw result before adapter/report assertions and full public result/
report before oracle. New errors stop, no financial retry or dropped output.

Independent arithmetic checks exact fills/quantities/fees, conservation, funding,
equity, actual source IDs/once-only net costs, open/closed support and official
JSON/text. Cold copy/pickle/stale-source checks reuse saved packets only.
Legacy financial outputs remain retained; no blanket historical/current parity
claim from a version number or from equal final equity alone.

Admission uses fixed-input estimates plus complete measured output checks,
not an unproven static bound. Keep full pickle output before assertions; use
the existing lossless packet codec to measure native256arrays/256KiBheader/
4MiBnumeric caps. Canonical financial JSON256KiB, public packet4MiB and full
public report2MiB serialized budget; no strip/clip/truncation to fit. Overflow
is retained failure, not permission to retry.

## Budget And Exit

Fresh grant60minutes/hardstop21November15:00UTC,900guarded commandseconds plus
120metadata/360custody within1380total,180seconds per command. One worker/thread,
RSS512MiBsource/2GiBnative, scratch128MiB, retained64MiB plus16publication,
diskreserve5GiBplusremainingpeak208MiB, RAMavailable512MiB/inodes10000.
Maximumsix attempted Python financial invocations, zero optimizer/JIT/build/
network/CI/release. Cold checks never run an account.

Final host PID/FD/maps twice/two complete inherited hash passes and exact ignored
inactive staging/test scratch cleanup; retain raw/public/report/source/FAILs/
wheel/data/env/cache. Local commit before exit. Only these two missing short-gap
policies and supported synchronous native action authority can close in scope;
partial-parent/venue/generic-financial action/wholeP0--P3/R04/R05/16.7/16.8 stay
open. Do not promote defaults or equate modeled OHLC with observed order flow.
