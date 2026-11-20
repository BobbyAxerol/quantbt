# RC09 Financial Lifetime And RC12 Resource Admission

20 November 2026 UTC. **REGISTERED_NOT_RUN**. Baseline `065b0b7`;
[continuing authority](COMPLETION_EXECUTION_CONTRACT.md),
[owner roster](REMAINING_RESET_CANCEL_SOAK_MAP.md#minimum-finite-future-public-roster),
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
No accounting, estimator, alpha, optimizer or native source change is proposed.

## Exact Origins And Accounts

Use current public native-currency event endpoint, audit retention, existing
financial work capture and one real native financial authority. Origins are
static scheduled orders, feedback callback and sequential package. A persistent
endpoint is reused; each call has a new independent account. Do not invent a
reset/cancel API for one-shot execution or claim legacy checkpoint works on
financial callbacks. Financial checkpoint scope is audited separately.

The unchanged tiny base fixture opens1000USD/zeroBASE, both quantum0.01, price
100USD/BASE, lot0.01BASE, quote fee0.001, no borrowing/funding. Buy100lots in
actual40/60partial fills: cash899.90USD/base1BASE/NAV999.90USD. Callback failure
after first40lots: cash959.96USD/base0.4BASE, incomplete NAVnull. Invalid raw
submit before fill: cash1000USD/base0, incomplete NAVnull; commands remain actual
raw ingress, not staged callback count.

High-churn fixture is16successive buy/sell round trips, each100lots@100,
fee0.10USD/fill:32commands/fills, cash/NAV996.80USD, base0. All IDs, scheduled
times, opportunities and package dependencies are fixed before any account.
Its explicit zero feedback latency is a different tiny control clock, not
venue calibration or an economic comparator to the base fixture.

Per origin: two pilot accounts (base/high churn),144main lifecycle calls and
one independent post-release account: **147calls/origin,441maximum financial
invocations**. Pilots do not enter the main counter. Seal exact runtime/expected
roster before stage. Full-ramp admission is conditional on all three pilots'
accounting/custody and a whole-queue time/storage forecast; no result-based
fixture/threshold tuning. Unexpected errors retain output/debit and stop.

Main cycles16/32/64/96 contain declared stresses:

- All origins16: high churn.
- Static/package32: post-native public adaptation failure;96: test consumer
  raises after complete public return. These are not failed native accounts.
- Feedback32: actual callback failure after partial fill;64: actual malformed
  raw submission;96: test-owned post-close error after native close succeeds.
  Capture original errors/work/committed prefix; staged cancel is not submitted.
- Other cycles are unchanged base requests. The following scheduled call is
  an independent recovery account, not a retry or telemetry replay.

Keep the first output and first failed-call output alive through reuse/release;
retain every full original output/error/work packet on disk before assertions.
Check complete amounts, fees, native-origin commands/fills and request identity.
Compare complete same-route base native outputs except explicit account-owner
identity, never erase unknown financial differences. Getter/close observer
calls are recorded separately. Readonly source output must survive owner drop.

## Resource Gates And Capability Limits

Source/pure/negative/architecture before fresh exact-wheel RECORD/origin/
handshake/zero-account surface. Existing b0e2074c0dcc83c27dcf85e2f7e89a1768845e7fedb5e79f1b8786541fcb0616
native0.4.4wheel only; no rebuild or installed fallback. Core1.2.1source proof,
not final installed pair. One financial worker/numeric thread, sourceRSS512MiB/
runtime2GiB, availableRAM512MiB, freeinodes10000. New hard stop22:00UTC,
2400commandseconds including240custody, source<=600s, runtimecommand<=600s,
account<=120s. Scratch<=256MiB, retained<=128MiBplus16MiBpublication/Git;
disk>=5GiBpluswhole400MiBforecast. No optimizer/fit/JIT/network/CI/release.

Main samples0/1/4/8/16/32/64/96/128/144/released record current/peakRSS,FDs,
threads/children, requestrefs and known native/work/retained-output ownership.
GC once per cycle; no allocator trim. Locked prior-owner plateau gates:
cycle64+RSSrange<=max8MiB/5%RSS64, positive slope<=64KiB/cycle; no unexplained
post-release FD/thread/child growth; stable request refs. Missing arena/cache
diagnostics are UNAVAILABLE/NOT_APPLICABLE, never invented zero. Output growth
required by complete custody is budgeted, not mislabeled a live-object leak.

Native caps256arrays/256KiBheader/4MiBraw, financialJSON256KiB/public2MiB remain.
Use existing lossless packed codec with complete field/array census and readback;
measured fixed-fixture bounds are not a universal static proof. Overflow stops
with retained failure, not truncation. No new funding/credit/product economics
or arbitrary callback/venue fidelity claim. RC10/other owners remain separate.

Cleanup only `.maturin/q121-16-7/attempt-001/financial-lifetime-01/scratch` after
hostPID/FD/maps, ignored/inactive inventory and two full protected hash passes.
Keep all original/failed packets, exact artifacts, data/alphas, environments
and offline dependencies. Preserve exact used-source/document preimages before
any successor; no automatic financial retry. Commit verified work locally.
