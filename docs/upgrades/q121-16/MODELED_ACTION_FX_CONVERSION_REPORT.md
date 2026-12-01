# Modeled action FX conversion /134

Audited Rust V6 computes closed-action PnL for the tested physical
owners after native spot conversions and their actual client receipts.
The scope covers static incremental orders, a linear book with V2 risk,
one foreign currency, and isolated or pooled cross margin.

## Reproduction and fix

The /133 wheel pair correctly booked the spot trades and final balances.
The V6 action plan refused the mixed linear and spot book. The action
reducer now joins each generated spot fill to its actual exchange
dispatch, native order, report and physical owner. It reconciles
signed base and quote cash and original fees for each fill. Settlement
requires both complete native client receipts and cleared balances.

With fees paid in reporting currency, Beta sells 95 foreign units at
2 and closes at receipt 23 with PnL +95. Alpha sells 20 units at 4
and 16 at 5. Its foreign balance clears at 25 while two client receipts
remain pending. Alpha closes at receipt 28 with PnL −278. The final
reporting-currency balances are 158 and 199. Two completed actions
give net PnL −183, allocated fee 19 and win rate 50%.

With the conversion fees paid in foreign currency, Alpha sells 20
and 14 units and Beta sells 94. The reporting-currency balances are
150 and 198, net PnL is −192, allocated fee is 25 and win rate is 50%.
The action basis uses the original observed FX rate of 3 for fees and
funding. Cash conversion uses the actual executable prices of 2, 4
and 5. With one unit of unfilled conversion quantity, the foreign
cash stays reserved and the action stays open. Missing FX observations
leave this outcome unavailable. Mismatched native fee, quote and
owner facts fail reconciliation.

## Local qualification

- 52 source cases and
  626 installed cases passed.
  The installed roster includes 20
  controls for /94 FOK and /95 depth rule changes.
- Four cold restores passed, including the saved /133 packet and
  three current checkpoints covering pending receipts and a foreign
  currency fee. The resumed suffix produced zero repeated fills.
- The wheel and ELF seals and 569
  Rust source hashes matched /133. This increment reused the qualified
  native wheel and its archived result of 1,095
  passed tests with 12 ignored.
- The direct core wheel and the core wheel rebuilt from the sdist
  matched byte for byte. The fresh offline install verified RECORD and
  imports and joined the exact installed regression result.
- Architecture and documentation gates passed. Reusing the native wheel
  avoided a new native compiler directory. Local build and test scratch
  was removed. Deduplicating the identical core wheels reclaimed
  2,387,968 filesystem bytes.

## Remaining scope

General outcome and restore, detached modeled owners, general native
margin, partial liquidity, asynchronous settlement, FX and hedge, and
phases 16.7 and 16.8 remain open. The historical Rust case still lacks
boundary evidence. Nautilus stays opt-in for owned stops. OHLC and OLHC
are declared model paths. CI and release await approval.

[Machine-readable result](modeled_action_fx_conversion_result.json).
