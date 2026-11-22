# Q121 Candidate Migration And Capability Boundaries

## Pair And Installation

Candidate core1.2.1 requires native0.4.4 on the existing supported Linux/glibc
x86_64 CPython3.11-3.13 marker. This local lane certifies only its actual
CPython3.12 wheel. Remote builds/consumers and public-index installation are
NOT_RUN, not implied by changing a version string. Do not retag or upload the
old0.4.3 artifacts under a new filename. Public installation remains native-first
after separately approved qualification and publication.

The core import remains `quantbt`; distribution metadata uses `quantbt-engine`,
not `quantbt`. The native distribution is `quantbt-native` and internal extension
`_quantbt_native`. User strategies need no new native import. No global setting
silently upgrades every existing account/endpoint into a native-currency run.

## Supported Contract Selection

| Surface | Authority and evidence boundary |
|---|---|
| Existing bar targets, pct-equity and portfolio | Preserve their own sizing, clock, gross-cross/netting and backend policies; not silently migrated to native-currency economics |
| Explicit financial request | Rust `run_financial_account_v1`, native-currency balances/debt/claims, declared schema-versioned carry/product/risk/order/liquidity/algorithm/package components |
| Arbitrage/portfolio family facade | Uses actual supported typed family request; not independent-equity sums, universal atomicity or calibrated venue margin |
| Generic callback | Python strategy policy; the declared native financial/execution authority remains separate from callback-language ownership |
| Existing WFO/Mode4/Mode5 | Original schedule, sampler, selector, scientific metric IDs, account continuity and information-right contracts remain; the financial scorer is a separate explicit version |
| Native-currency financial WFO provider | Explicit `FinancialWfoProviderV1` builds actual requests with opening/closing/daily-grid and nominal economics identity; independent diagnostic accounts versus one carried deployment owner. Mode2 and diagnostics-first financial Mode5 reject; an ordinary financial request/envelope does not activate this route |
| APF | Read-only retained account evidence and exact external-flow boundary valuations; no default score, capital or allocation change |
| Canonical plots | Optional retained-fact projection, lazy Matplotlib, actual domain units/availability and additive keyword-only options; no execution replay |

See actual public examples in
[folder/frames APF](../q121-13/folder_and_frames_examples.py),
[APF contribution](../q121-14/public_example.py),
[completed endpoint exports](../q121-15/public_example.py) and installed
consumer receipts indexed by this phase. These are public synthetic qualification
controls, not private alpha economics or live venue profiles.

The [financial WFO contract](../q121-16-3/financial_wfo_contract.md),
[bounded route tests](../q121-16-3/BOUNDED_QUALIFICATION_REPORT.md) and
[current original public-report control](FINANCIAL_ORIGINAL_PUBLIC_WFO_REPORT.md)
have distinct evidence scopes. Missing/stale marks, FX or flow boundaries remain
invalid; terminal NAV is not a path. Finite nominal contract support does not
certify arbitrary carried-order policies or independent OOS economics.

## Handshake Distinctions

Actual financial transport checks callable native execution, independent component
schema versions and core/native product compatibility. No missing schema/capability
is inferred from the0.4.4 label. The separate canonical execution-envelope reader
`q121_boundary_descriptor` is not exported by this selected native artifact;
explicit requests requiring that reader remain rejected with
`SCHEMA_HANDSHAKE_REQUIRED`. Contract-validation fixtures for that proposed
envelope are not proof that native supports it. This distinction must remain in
the capability matrix, not be hidden by manufacturing a descriptor in Python.

## Numerical Correction

In reporting-only exact TWR, positive finite unit NAVs can produce a quotient
that underflows float64 to zero. Previously this could report a null log return
or raise at full redemption. The candidate uses a log-difference fallback only
for that positive underflow branch. Ordinary quotient/log bits, raw accounting,
fills, fees, objective, Ridge, sampler and WFO methodology are unchanged. Negative
NAV remains a real loss; the correction does not clip bankruptcy or invent NAV.
Corev1 artifacts predate this repair; Corev3 and its sdist-built wheel certified
that earlier numerical source. Those receipts remain historical, not certificates
for later execution/report changes. The [final producer admission](FINAL_CORE_ARTIFACT_ADMISSION.md)
registers current-source wheel/sdist qualification without rewriting old receipts.

## Rollback And Limits

Before using a newly selected artifact, rerun its exact-pair imports and
contract-specific smoke. A rollback selects the previously approved full pair
and the matching data/profile/request contract; it does not rewrite accounting
facts or make Q121 requests compatible with an older reader. Keep original
failed receipts, source hashes and product-version mismatch rejection tests.
This local phase performs no deployment or automatic default promotion.

Do not claim isolated collateral, simultaneous hedge inventory, venue-exact
liquidation, hidden queue priority, observed RFQ access, inverse order matching,
arbitrary full-WFO recovery, fsync/OS-crash survival or economics beyond the
corresponding qualified tuple. Synthetic/observed/calibrated statuses remain
separate. Q121-15's27 inconclusive benchmark comparisons remain inconclusive.
