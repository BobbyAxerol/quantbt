# Q12111 Joint Risk Acceptance Plan

Historical design note, retained separately from executable receipts. MAIN owns
compilation and execution. The dedicated public joint-risk oracles are now in
`tests/packages_q12111/test_joint_risk_atomic.py`; the phase report binds their
final actual result. Funded spot/RFQ tests alone are not a joint-risk certificate.

## Transaction Boundary

MAIN's workspace gate retains candidate shape checks, causal dependencies and
`FinancialAccountV1.preview_batch`. With configured risk, only the per-leg risk
decision may be deferred while `package_atomic_preview` is true inside the
checkpoint. Clear that flag before mandatory final joint verification, and
promote only the verified workspace. Ordinary order admission remains unchanged.

Compare pre/post native risk at the same eligible frame, with no planner action
or future price/FX substitution. Unit identity, valuation availability, initial
and maintenance shortfalls, and native-currency shortfalls must remain valid and
must not worsen. A successful atomic packet must not inherit a preview flag.

This is gross-funded account atomicity, not unfunded net-credit execution.
Reservations, cash, inventory and fee debits still pass the existing ledger for
each staged leg. A later sale credit cannot fund an earlier unavailable debit.
There is no independent-event drain, temporary borrowing or settlement shortcut.

## Mandatory Joint Oracle

Use two distinct linear instruments, multiplier one, quantity quantum one, price
100, and one physical account with five cash units. Configure scenario risk with
two parallel scenarios, both instruments at 90 and both at 110, no fees, margin
scale one and no floors/addons. Submit +1 of the first and -1 of the second in
one declared account-atomic packet.

Each isolated opening leg has worst scenario loss 10 and initial shortfall 5.
The joint packet has zero scenario loss and zero initial/maintenance shortfall.
Expected acceptance requires both actual fills, final positions +1/-1, unchanged
cash five, no remaining reservations, one atomic success, and the flag cleared.
This is the mandatory positive witness for joint risk, not a per-leg-safe proxy.

Add a scenario with marks 90/110: the joint position loses 20 against cash five.
Expected rejection preserves the complete precommit ledger, orders, reports,
liquidity, queues, fee volume and IDs, apart from explicit rejection metadata.
Missing, future, stale or mismatched risk inputs must also reject explicitly.

## Fault And Causality Evidence

- Fault stages 1 through 7 must discard the full workspace and preserve prior
  independently committed fills. Compare native snapshots before and after.
- Stage 8 occurs after promotion: retain both fills and consumed quote capacity,
  report `CommittedOutputIncomplete`, and forbid an unqualified retry/resume.
- Leave a distinct independent event queued beyond the current frontier; neither
  the success nor rejection path may dispatch it while staging the packet.
- Keep native quote availability, client receipt and physical remaining capacity
  separate. Client quote wakes must be deduplicated at receipt, not availability.
- Verify a two-unit matched portion at signed ratios +2/-3 produces +4/-6 while
  a five-unit parent remains incomplete. Parent FOK instead requires all five.

## Public Spot Controls

`tests/packages_q12111/test_public_atomic.py` supplies literal native-count
oracles for funded RFQ/spread portions, signed fees/rebates and limits, quote
eligibility, receipt/revocation clocks, shared quote capacity, independent public
liquidity, and atomic rollback on missing liquidity/inventory. These are authored
tests, not executed evidence or a joint scenario-risk certificate.
