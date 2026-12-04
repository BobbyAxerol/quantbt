# Modeled placement handoff /137

The opt-in native V6 working-order handoff now carries a dispatched
placement whose declared business response has yet to take effect. The
successor verifies the sealed original place command and the association
between its pending command, response and order. At the cut the order has
zero actual fills, zero working demand and zero reserved resources. Its
exchange response uses the original event and times.

## Execution and accounting checks

The exact /136 pair retained the typed Submitted state at time 12 in
both isolated and pooled cross. Its export required the original owner
checkpoint. The uninterrupted owner supplied the expected outcomes and
client receipts for both books.

- An accepted IOC with one eligible lot at 49 executes that lot at 13.
  Native cash is 125 in the settlement currency, including the one-unit
  fee, and three lots of the original position remain open. The client
  still sees the original four lots at 14 and receives Accepted and
  Filled at 16.
- An accepted FOK facing one available lot for two requested lots
  cancels without a fill. The withdrawn-quote IOC also cancels without a
  fill. The explicit rejection executes no fill. Native cash remains
  177, all four original lots remain open and the terminal receipt
  arrives at 16. Every tested branch ends without a stranded reserve.
- Fresh-process restore covers a checkpoint before effect and a
  checkpoint after effect and before receipt for each of two cases.
  The latter reports the original result without another fill or cash
  posting.

## Local qualification

- 31 focused cases pass, including 8 new detached placement cases.
- 655 installed cases pass, including 20 /94 and /95 controls.
  The existing core wheel and sdist are reused. The byte-identical
  sdist-derived wheel is installed independently offline with the new
  native wheel in 6.14 seconds.
- 4 cold checkpoint restores pass, and Rust passes
  1,095 tests with 12 ignored.
  The module ownership gate passes. Cleanup reclaims 303,648,768 observed filesystem
  bytes. The exact prior and current artifacts and output receipts remain.

## Remaining scope

General outcomes and restore, native depth and queue, generated
maintenance, pre-dispatch placements and broader strategy/package
composition remain open. General native margin, partial, async, FX
and hedge and Q121-16.7/16.8 remain open. The historical Rust case
lacks boundary evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC are declared paths. CI and release await approval.

[Machine-readable result](modeled_placement_handoff_result.json).
