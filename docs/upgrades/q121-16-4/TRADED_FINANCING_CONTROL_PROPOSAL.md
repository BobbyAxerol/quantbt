# Native Traded-Financing Control Admission

Status: OWNER_APPROVED_BOUNDED_FOUR_CONTROLS (9 November 2026).
The owner approved exactly the four controls below, not the long campaigns.
Machine admission: [traded_financing_admission.json](traded_financing_admission.json).
The [capture envelope](CAPTURE_ENVELOPE_SOURCE_REVIEW.md) and the
[combined oracle](COMBINED_ORACLE_AND_CAPTURE_REVIEW.md) are prerequisites;
the [long tranche](LONG_CAMPAIGN_PROPOSAL.md) remains separately unadmitted.

## Goal And Scope

Close the specific gap between a native **flat** loan pilot and the independent
combined traded-debt oracle. Run two short, public conformance fixtures through
both the financial-family and generic event facades: **four fresh native runs
maximum**, including failures. This is a new grant, not a reset or use of the
original 16/18 pilot ledger. No completed optimizer or financial pilot is rerun.

Reuse the exact retained Jan 3..10, 2022 ETHUSDT spot/perpetual/funding inputs,
their decimals/gaps and the existing source/pilot parameters. Opening is flat
20,000 USDT; one 1,000-USDT loan from finite 5,000 credit; simple 5% Actual/365,
noncapitalizing daily accrual; entry quote budget 2,000, fee 0.0004, modeled
gross IM100%/MM5%, zero modeled slippage. No funding clock is rounded or price
refreshed without an eligible source fact.

These are **forced-entry conformance controls**, deliberately different from
the pilot's positive-basis signal, which was inactive that week. They do not
claim an alpha entry, economic benefit, independent OOS, or satisfy the long
30-fill/20-campaign gate. The old inactive result remains unchanged.

## Frozen Cases Before Outcomes

| Case | Entry/exits and financing | Required interpretation |
|---|---|---|
| Full | Native package borrows once; policy waits for received principal before submitting spot entry at Jan 3 01:00. Hedge only actual received spot. At Jan 10 01:00 release actual spot, then reduce released hedge; repayment not before exit+1 ns, budget 2,000. | Verify combined fills/fees/funding/principal/interest and every retained NAV. Report actual rejections/residuals, not requested lots as fills. |
| Adverse | Same prescribed entry clock, but modeled entry liquidity is half the full profile. Supply no hedge-exit opportunity; retain surviving hedge. Repayment budget is explicitly 500, interest-first. | Verify partial fills, outstanding position and nonforgiven principal/interest. Lack of an exit is not a flat account, closed campaign or missing liability. |

Loan package actor/locus and zero-latency rules stay as the pilot, with no
native-spread/venue guarantee inferred. There is one borrow and one repayment
attempt, no recall, new loan fee, capitalization or cash-shortfall policy.
The combined checker must reject an unsupported shortfall instead of applying
an unregistered arithmetic convention. The 500 budget is a prescribed servicing
limit, not inferred inability to pay from native output.

Inputs and policy objects must be identical within each family/generic pair,
but mutable strategy/account/order/liquidity/RNG state must be new. Full and
adverse cases are different declared requests, not a parity pair. Compare
physical facts, order lifecycle and policy decisions independently. A matching
facade alone is not an accounting oracle.

## Native And Output Gate

Use only the exact source-bound V2 native wheel; restore via the verified
`observation164_candidate --restore` helper without replacing site-packages.
Freeze constructor/policy/clock/source hashes before launching. Each request
declares V2 5,000 snapshots / 40,000 cells and 4,096 cumulative clock events in
both carry/order components. Keep the original daily/terminal grid and full
requested audit observations; no output suppression or independent-account
equity splice.

Finance and the complete typed packet are sealed before rendering. The cold
combined checker reads the original buffers, source prices/rates, actual fills
and declared loan law; it must not replay execution or normalize debt out of
the real wallet/NAV path. Check all observations, not just terminal equity.
Retain actual work, missing facts, failure/partial packets and first divergence.
Any new financial mismatch stops the tranche; no automatic retries or cap
increase. Correctness PASS is independent of profit sign.

## Approved Resource Grant

- One financial worker and one numeric thread; RSS <=2 GiB and >=512 MiB
  available RAM. No other service, notebook or environment is stopped.
- At most four fresh native executions, <=120 seconds/command, <=900 seconds
  aggregate preparation/execution/cold-check work, including failures.
- Existing entire-phase retained cap **64 MiB** stays; scratch <=64 MiB and
  incremental forecast 32 MiB; free disk >=5 GiB plus that forecast and at least
  10,000 free inodes. If output cannot fit, do not launch.
- Retain exact old/new wheels, original pilot ledger, source/raw/failure evidence.
  Register only the exact native-import and control pytest scratch roots;
  inspect host PID/FD/maps/cwd and protected hashes before terminal cleanup.
- No build, new package/environment, HTTP, optimizer, ML fit, CI, push, release
  or Q121-16.5 activation. The later nine long sessions and 96-MiB retention
  proposal are **not** admitted by this control grant.

## Exit And Following Decision

Four named cases have complete physical/accounting/policy disposition and
independent expected-value reconciliation; output capacity and source rights
are checked; packet size/runtime are actually measured; cleanup and local
commit close this tranche. A negative result is kept and blocks long launch
when it contradicts the supported contract.

Use the resulting **active** financing work/packet measurements to finalize the
long candidate's request/writer/source envelope. Then request its separate
two-year/loan/resource admission. Funding/basis/financing remain only part of
16.4; pair/basket/triangle/cross-venue/calendar and owner-reviewed blocked
options/receipt targets still need their explicit final dispositions.
