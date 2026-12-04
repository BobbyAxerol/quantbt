# Intrabar Ordered Risk Continuation

19 November 2026 UTC, baseline `78009f1`. The owner has explicitly reaffirmed
implementation approval for P0--P3. This is P0 correctness work, not a new ML,
sampler, alpha study or permission for CI/release. Follow the
[P0 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[clock](../../contracts/v1_1_execution_clock.md) and
[completion/cleanup authority](COMPLETION_EXECUTION_CONTRACT.md).

## Reproduce Before Correction

Save complete reference inputs/outputs before assertions for six tiny controls:
long/short190 at100, equity1000, leverage20, maintenance5%, adverse-first path
crosses maintenance before stop90/110; solvent19-contract stops; true insolvent
opening40; and a solvent opening80 technical exit before the later wick. These
controls distinguish actual opening insolvency from insufficient initial margin.
An adverse-first190-contract path crosses maintenance at about99.723long or
100.251short, before90/110. The declared ordered result must liquidate, rather
than report a completed ordinary stop at negative equity. Preserve old results
as legacy reproduction, not a correctness PASS for the new policy.

## Prospective Correction Contract

Add opt-in `intrabar_bracket_chronological_v1` on the existing intrabar endpoints.
Require explicit OHLC/OLHC and post-entry-fee admission. No new account owner,
fill matcher, fake integer grid or inferred intrabar timestamps. Keep the old
engine ID, defaults, fingerprints and scientific outputs unchanged.

Open valuation and genuine maintenance failure precede ordinary open commands;
opening funding precedes same-boundary fills and is followed by another risk
check. New entries are marked from actual fill back to opening reference before
path risk. Walk the declared segments with first-passage events, maintenance
first at ties, then stop, then TP. At closing price arrival, risk precedes funding;
then apply declared settlement, check risk again, then endpoint protection.
Trailing updates apply only to later bars. Existing zero-equity liquidation
and separately disclosed account-adjustment convention remains, not exchange
liquidation fidelity. No always-exit-first or disabled margin checks.

Reuse existing first-passage geometry and actual intrabar mutation/outcome
helpers. A shared versioned native policy must be in request/terminal identity;
old wheels must fail before execute. Source-only additions are not advertised
as installed capabilities. Python reference and Rust must agree on literals;
unqualified Numba/new-contract combinations reject explicitly, not fall back.
Legacy multi-TP is unchanged; new policy also fixes price-arrival risk before
closing funding for its existing walker. Regime/search/Ridge/account scope is
unchanged. Full P0--P3, WFO and final artifacts remain open until separately
qualified.

## Diagnostic Fixture Successor

The first reference call failed in level resolution: the diagnostic supplied a
string where the reference's typed intent expects `IntrabarLevelMode`. It did
not complete an account and is UNCERTIFIED; keep its log/debit and5.52s cost.
Correct only the fixture enum and persist input/debit before the call, plus any
exception. Allow one successor of the six-case roster, not a retry of successful
finance (there are no successful accounts yet). No production change or native
execution; the original source pins/FAIL remain. Cumulative reference calls<=7.

## Native Unit Fixture Correction

The first complete156-node execution suite had155PASS/1FAIL. The failed new
fixture incorrectly expected native legacy to return the reference's -900;
native legacy actually panics at its existing nonnegative metric guard. Keep
that panic/FAIL and all costs; do not relax the metric guard or change legacy
execution. Correct only that test's legacy expectation to the recorded panic.
Preserve the original exact test source/binary, recompile and execute only the
changed node. Reuse155unchanged PASS by exact production/source-body/log identity;
report that reuse separately, not as156fresh tests. New-policy expectations and
all production arithmetic remain unchanged. Native finance still requires all
current gates, no automatic retry of a failed external account.

## Gates And Resources

Opening14:00:07UTC, hard stop18:00:07UTC, one financial/compiler worker and one
numeric thread. Whole commands<=2400s; source<=180s/command and512MiB RSS;
native/compiler<=900s/command and2GiB RSS. Keep RAMavailable>=512MiB and
disk>=5GiB plus whole3GiB scratch+112MiB retained/publication forecast.
Native wheel build additionally needs available RAM>=1850MiB before launch.
Source/pure/format/architecture and literal tests precede native qualification.
The source test roster makes four new reference-policy executions, with complete
input/output packets retained. After all source and Rust/FFI gates PASS, at most
16tiny new native clinical invocations are admitted: six original shapes under
the new policy, compact/score, open/close funding-induced MM, endpoint/prepared
and multi-TP controls. Save the frozen roster and zero-account preflights before
finance. Independent literal amounts and complete cold readback precede any
claim; unchanged legacy financial accounts are not rerun. A fresh exact wheel,
RECORD/origin/handshake and current source pins are mandatory before these calls.
No optimizer, completed account/study rerun, network, CI/push/release.

Register exact source and preserve preimages before edits; disjoint source
delegation is allowed, no concurrent build/finance. Save full packets before
assertions and all FAILs/costs. Test genuine opening MM, risk-before-stop,
stop-before-risk, risk/stop/TP ties, funding-induced MM and credit at already
breached close, gaps, fees/slippage, trailing, reversal, retention/reset and
future suffix mutations. Any new failure stops its financial roster; recover
cold first. Host ownership and two complete protected hash passes precede exact
inactive scratch cleanup. Preserve exact artifacts, all evidence, dependencies
and private source/data. Never call a source-only or bounded result full P0 PASS.
