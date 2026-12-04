# Q121-16.7 R06 - Exact Native Financial Boundary Controls

20 November 2026 UTC; baseline `5fbd4cd`. Authority:
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[source qualification](CARRY_BOUNDARY_SOURCE_REPORT.md),
[16.7 plan](../../../upgrade/implement.md#q121-16-7) and
[guide 15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
No completed optimizer, observer or long Carry account is rerun. These are new
bounded current-artifact conformance controls, not a new market/economic study.

## Artifact And Gate Order

Reuse exactly native0.4.4 wheel SHA256
`c02dc97b9127374f798e9569167626a5c9bbd962b66f4e3dcc26229516d44f76`
from `terminal-score-calendar-native-01`; require current Rust source pins to
match its sealed producer, default release/output seal, complete RECORD,
fresh staging, extension hash/origin and actual descriptor/API0.4/coreABI0.5.
Current core comes from pinned source, not an installed-wheel claim.
No compile/build/reinstall into the primary environment.

Before accounts: finish all source writers; seal roster, request identities,
source/artifact/callback bindings and output forecast; pure/negative writer,
oracle and guard tests; architecture; stage and zero-account handshake/prepare.
Run only the first carry score pilot, check full custody/accounting/runtime;
then admit the remaining seven already registered controls when gates PASS.
Each account intent and actual bridge/request identity is durable before native
dispatch. Save native output before metric/assertion, full public score/report
before assertions, then independent cold readback and score/audit reconciliation.
New failure retains all output/error/work and stops; no account retry.

## Exact Eight-Account Roster

Each row runs `score` and `audit`, independently from declared opening state.
No alternative params, thresholds, horizons or random seeds are searched.

| ID | Registered source/input contract | Independent expected facts |
|---|---|---|
|carry-base | Public Carry fixed100 spot/perp, literal8h rates, day2..5, params lookback3/entry0; original fee0.0004 and quantum |2fills of19,992lots, quote fees1.59936, net funding+0.19992; terminal NAV19,998.60056, spot backing and short retained |
|carry-partial-exit | Public Carry day2..8, fixed100, original risk-observation plan, `constant_risk=False, observed_risk=True`, partial spot capacity4,000lots at day5+1h |6actual fills, exits follow released spot exposure, final flat, NAV19,996.52144; no fake acceptance-as-fill |
|continuous-funding | Two sealed2day policies; opening short3/basis100 and debt100, partial spot/hedge fills at boundary; authoritative pre-fill quantity |4fills; requested entitlement999 must resolve actual short3 before same-time close fills; funding+0.30, final NAV19,900.30; no policy-boundary reset |
|terminal-obligations | Two sealed2day policies; finite borrow1,000, interest7, receivable11/payable3, pending cancel6h, final order reserve20 |0fills; boundary still reserves30 during pending cancel; final buckets(20,980,20,0,1,000,7,11,3), NAV20,001 and liabilities retained |

Source fixtures are the current public tests `test_public_carry.py`,
`test_carry_exit_admission.py`, `test_continuous_boundary.py` and
`test_terminal_obligations.py`. Extract their typed config/window by stopping
at the existing execution call during preparation; do not run their embedded
assertions or account then rerun it for capture. Hash/authenticate each fixture
and its `test_public_runtime.py` dependency. Native execution uses the actual
`execute_window`/financial WFO owner and original permitted-callback wrapper.

Record wrapper dispatch clocks and actual callback deltas, fresh strategy
instances, original request/economics IDs, native balances/positions/postings,
fees/funding, daily NAV validity and residual obligations. Account/balance
units remain their actual fixture quanta, not guessed USDT counts. For the two
Carry cases reuse the independent Decimal actual-fill/funding oracle; for the
boundary/obligation cases use separately stated exact bucket/NAV arithmetic.
Score/audit financial state and all daily NAVs must agree; differences in
optional audit rows do not change economics.

Before execution, source review confirms `score` may omit optional fill/carry
audit rows. Run the Decimal per-fill/entitlement oracle on the audit members;
score members must independently match literal daily wallet/position/NAV
arithmetic and subsequently the audit member's full financial state. Report
that distinction explicitly, never fabricate a missing score fill ledger or
force audit retention into the score arm. No financial control has run yet.

## Output, Resource And Recovery Contract

All prices/rates/availability/rules/capacity are SYNTHETIC/MODELED inputs with
ACTUAL_NATIVE execution, not observed market data or venue calibration. Use
the already qualified full-getter packed custody codec with explicit provenance.
Do not use the research recorder's real-price label for these fixtures.
Per native packet:<=256arrays/256KiB header/4MiB; retain all fields, masks,
errors and complete output before cap assertions. Allow up to4 bounded segments
per account, aggregate raw/encoded<=4MiB; this is a bounded capture contract,
not an unproved static bound on every possible Python failure. Overflow stays
FAIL and stops, never truncates. Financial JSON<=256KiB, public supplement<=2MiB.

One financial worker/numeric thread, RSS<=2GiB (pure<=512MiB), RAM available
>=512MiB. Queue wall<=90minutes/hard stop04:57UTC, commands<=1,800seconds
cumulative, <=120seconds/account command. Scratch<=256MiB, new retained<=64MiB,
disk>=5GiB+320MiB forecast and10,000free inodes. Preserve all failures/costs;
no automatic retry or budget reset. No optimizer/fit/build/network/CI/release.

Only cleanup inventory:
`.maturin/q121-16-7/attempt-001/carry-boundary-native-01/scratch`.
Require host PID/FD/maps inactivity and two protected hash passes; preserve
exact artifacts, all scientific/failed evidence, source, private inputs,
current environment and offline dependencies. Parent custody is
`carry-boundary-source-01/publication/final-protected-delta.json`.

## Claim Limits

These controls may close their named current-native R06 boundaries only after
actual gates PASS. They do not restore the original lost public/work graph,
certify global binary equivalence of the old long accounts, qualify sustained
R07soak/resource targets, or close R04/R05/16.7/16.8/P0--P3. Final installed
core/native consumers and release remain separate mandatory gates.
