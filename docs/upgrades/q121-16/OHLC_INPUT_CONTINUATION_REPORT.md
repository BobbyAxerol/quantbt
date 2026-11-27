# Owned OHLC input continuation

The existing Rust FullSession now has a bounded bar-input owner that can admit
new prepared market/calendar/capacity inputs without constructing a second
account or replaying prior bars. This advances R1B/R2/R8 of the
[complete requirements](GENERAL_COMPLETION_REQUIREMENTS.md). It is engine-source
progress; Python endpoints and installed native15 do not expose this new API.
The public installed pair remains the [29 pair](FINANCIAL_STREAM_DRIVER_REPORT.md).
General outcome/restore and native margin/partial/async/FX/hedge remain OPEN.

See [admission](OHLC_INPUT_CONTINUATION_ADMISSION.md),
[ADR30](../../adr/ADR-Q121-030-owned-bar-input-continuation.md) and
[machine result](ohlc_input_continuation_result.json). The private evidence root
is `.maturin/q121-16-8/attempt-002/ohlc-input-continuation-30`.
Local acceptance additionally requires its `exit-custody.json` and the terminal
receipt referenced there; this report alone is not a cleanup certificate.

## Contract and implementation

`BarInputStreamV1` binds a pristine, configured FullSession before its first
bar. `append_bar_inputs_v1` admits complete immutable prepared inputs only
after checking the exact existing market bits, opening clocks, symbol count,
window start, modeled path, ingress, costs, risk, retention and old capacities.
Admission advances the generation without applying a financial bar. Retrying
the latest generation returns the saved receipt without mutation. Failed
admissions preserve the complete checkpoint. Resource bounds refuse rather
than truncate. Shared Arc ownership avoids copying inputs during each step.

`step_bar_input_stream_v1` calls the existing committed execution method and
returns its actual payload, including a committed boundary error. It tracks
cumulative and physical suffix work separately even with detail mask zero.
Pending orders, parent protection, owned lots, consumed capacity, funding and
latched residual liquidation stay in the same account. Finalizing inputs
requires all admitted bars to be processed; it does not flatten inventory,
settle obligations or certify an action/outcome.

QBTBS001 retains the admitted inputs and committed state, bounded owner
metadata (4 MiB) and independent caller bytes (1 MiB), inside the 32 MiB body
limit. A fresh process supplies only its known original root and expected full
packet SHA. Decode validates off-target, then restore rotates live authority
without dispatch. The existing QBTSC003 and QBTFC001/002 layouts remain separate.
The cold inspector constructs no account and cannot establish original-root
possession or grant restore/action authority.

## Defect found and fixed

The second-process control restored a checkpoint taken after a prior input
extension. Financial state and orders restored, but the old committed-state
helper restored audit records into the pristine root's shorter audit window.
The next bar failed preflight with “native order ambiguity bar is outside the
declared capture window”. No financial step or new fill executed in that failed
attempt. Its original packet, fallback, failure log and exercised ELF remain.
The strict cold inspector also rejects its inconsistent audit window.

The new bar restore now stages the extended audit bound before publication and
applies it with the restored market range. The legacy helper remains byte exact.
The repaired control restores the original partial suffix and commits only the
remaining exit bar: inherited fills 2, physical suffix fills 1, cumulative fills
3, final equity 1044.6. It does not replay the inherited bars.

## Independent financial checks

Cold gate `cold/all-03/receipt.json` qualifies 12 completed controls from original
outputs: 38 committed steps, 22 actual fill executions, 119 decoded checkpoint
views and one additional failed original strictly rejected. Two failed producer
prefixes stay failed. Across all attempts there were 15 account constructors
and four restore publications (one belongs to the failed audit-window attempt).
Three restore publications belong to completed controls. The 1026/1028 filtered
libtest cases were not executed by these named commands.

| Control | Literal financial result |
|---|---|
| Pending partial entry across append, mask-zero fill, funding and exit | 3 fills; gross 50, fees 4.3, funding paid 1.1, net 44.6, equity 1044.6 |
| OHLC buy limit 95 with owned TP | Earlier high 110 cannot fill a later entry's TP; entry 95, next opening improvement 105; fees 2, net 8 |
| OLHC with the same OHLC values | Entry 95 then TP 104.5 in the same declared path; fees 1.995, net 7.505 |
| Residual liquidation with maintenance 0.5 of notional | Entry already breaches; capacity is exhausted, then forced fills 100/70/60; fees 12.7, funding 6.2; separate insolvency credit 48.9 |
| First crossing with maintenance 0.05 of notional | Solve `76 + 4*(p-100) = 4*p*0.05`, giving `1620/19`; residual fills 70/60; fees 12.257894736842106, funding 6.2, separate credit 63.194736842105264 |
| Nonzero window, two symbols, V5 close ingress, multiplier 2 | Short 2 at 50, exit 30; gross 80, fees 6.4, funding credit 1.6, equity 1075.2 |
| Input finalization while inventory remains open | Position 1 and equity 999 remain; no invented close or completed action |
| Three process stages from the original two-bar root | Prefix 1 fill; first restore executes 2 suffix fills; second restore from the saved partial suffix executes only 1 remaining fill in its independent continuation |
| Admission/restore bounds and authority guards | Changed prefixes/configurations refuse atomically; latest retry is read-only; full caller/metadata budgets restore; stale/reset owners and post-finalization new input refuse |

The first liquidation oracle incorrectly divided maintenance by leverage even
though the fixture configured maintenance as a fraction of notional. The
existing [account contract](../../contracts/v1_1_linear_accounting_fill_replay_v2.md)
defines initial margin with leverage and maintenance without that division.
`liquidation-oracle-contract-correction.json` preserves the derivation, the first
cold FAIL and original oracle. A separate control with ratio 0.05 checks the
intended intrabar crossing. The original successful account was read again,
not re-executed. Two other fixture/build failures and the cold diagnostic-string
failure are retained; five command failures total remain FAIL.

## Source, artifacts and remaining work

The final unit ELF has SHA256
`18fc925462bda5239db2ff522cf1a2582bd91cf77e390340700713ea17f9e4b2`; its source pins and the exact earlier exercised ELFs are in the
private unit manifests. The cold reader is retained at
`3c7aef71785aad3bca7f8649f9ce59d9f747a0de9a9c51f227ad50f7db62a0f6`.
`source-proof-final.json` proves the old kernel/capture/restore bodies and wire
layouts unchanged: 516 of 523 prior native inputs and all 743 Python modules
remain exact. The prior 2935 pure nodes are reused on exact Python dependencies;
they were not rerun as new financial proof. The architecture gate passes.
No wheel/sdist/native producer or endpoint default promotion ran in this lane.

Next required work includes the shared native/Python driver and exact installed
artifact joins for this bar owner, controller/cancellation/retention compositions,
automatic outcome sources and general imported ownership/correction lineage,
shared strategy/package async authority, actual isolated and cross native
margin, causal multi-currency economics and independent hedge inventory. These
requirements remain open; the named linear-account controls do not replace them.
Historical Rust missing boundaries stay missing. Frozen legacy reproduction,
ordinary portfolio close-target allocation, opt-in Nautilus owned stop and
declared OHLC/OLHC paths keep their recorded scope. No CI/release/push or main
arbitrage/orderbook/FFI phase is authorized by this checkpoint.
