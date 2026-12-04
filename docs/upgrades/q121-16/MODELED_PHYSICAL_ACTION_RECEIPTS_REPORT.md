# Modeled physical action receipts /133

Audited Rust V6 can close actions for disjoint physical accounts using
modeled linear executions and actual native client receipts. The opt-in
`financial_modeled_action_receipts_v1` capability accompanies the existing
actual-clock and receipt capabilities on the original typed request.
The same owner and sealed receipt policy continue across stream restore.

## Reproduced and fixed

The exact /132 pair booked both flat physical accounts and the correct
balances. Its V6 action plan refused the modeled stream, and the native
receipt reader returned no modeled roster. The current owner captures
the actual client dispatch roster for the qualified modeled profile.
The reducer joins each generated fill to the native execution link,
position posting, account, order and report ID. Two orders filled by
one match keep distinct receipts. Stream outcomes require explicit
finalization at the requested evaluation cutoff.

In isolated and pooled cross margin, Beta closes at receipt 17 with
net PnL +48. Alpha flattens at matching time 18 and receives its last
fill at 21. The separate amendment receipt arrives at 22 and closes
Alpha with net PnL −182. At cutoffs 19 and 21 only Beta contributes to
closed-action metrics. At 22 and later the population is two actions,
net PnL −134, allocated fee 6 and win rate 50%. The final native cash
counts are 36 and 105. Actual funding is −30 and +10.

The two-currency control fixes each fee and funding charge using the
original observed FX dispatch. Outstanding foreign balances keep the
actions open, even after both positions and every client receipt have
completed. The original owner checkpoint provides modeled continuation.

## Local qualification

- 125 source cases and
  597 cases on the installed artifacts passed.
  Two stale funding test calls now provide the existing detached-origin
  argument so the controls exercise signed funding reconciliation.
- Three fresh-process restores cover pending fill plus amendment, pending
  amendment alone, and the foreign-cash obligation. The /132 pending
  amended-fill packet restored under the current pair with zero repeated
  fills. The old native wheel refuses the new receipt authority.
- The installed roster includes 20 controls for /94 FOK
  and /95 depth rule changes.
- Direct and sdist-rebuilt core wheels matched byte for byte. Fresh
  offline install checked RECORD and imports. The identical derivative
  used the direct installed regression receipt.
- The changed Rust engine passed 1,095 fresh tests with
  12 configured to be ignored. Architecture and documentation
  checks passed. Cleanup reclaimed 304,345,088 filesystem bytes.

## Remaining scope

General outcome and restore, modeled detached-owner history, non-linear
and shared-account strategy inventories, general native margin, partial
liquidity, asynchronous settlement, multi-currency conversion and hedge,
and phases 16.7 and 16.8 remain open. The historical Rust case still lacks
boundary evidence. Nautilus stays opt-in for owned stops. OHLC and OLHC
are declared model paths. CI and release await approval.

[Machine-readable result](modeled_physical_action_receipts_result.json).
