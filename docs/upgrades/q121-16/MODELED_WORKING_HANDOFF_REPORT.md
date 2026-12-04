# Modeled working order handoff /136

The opted-in native modeled V6 owner transfers live incremental orders
on the ordinary opportunity matcher. The predecessor seals remaining
liquidity and its original clock, order and reserve identity, the current
accepted revision, scheduled command/expiry work and original pending
client receipts. The successor admits later opportunities and orders through
the same matcher and financial journal. Declared pending amend and cancel
responses keep their original event ID and effective and receive clocks.

## Reproduction and repair

The exact /135 pair refused to transfer the live FX order with 20 of 36
units filled. It also refused a partially filled linear order with a
pending amendment. The new capability carries the live native order state
with the previously settled cash, and restores the client-known state
independently. An intermediate run found that a new liquidity ID could
reuse an old source sequence and refill the opportunity. The continuous
owner rejected that input. The final successor rejects reused external
event IDs, source-sequence pairs and liquidity IDs before admission.
The original price, age and unspent quantity remain authoritative.

## Matched accounting and causal controls

- In isolated and pooled cross, the spot owner cuts at 24 and executes only
  the remaining conversion at 25. A third owner receives its pending
  receipts at 26 and 28, with zero local fills. When fees are paid in the
  reporting currency the final native cash counts are 158 and 199, net
  PnL −183 and fees 19. With the fee paid in the foreign currency, the hold
  before the last fill is 14 plus one available unit. The final cash counts
  are 150 and 198, net PnL −192 and fees 25. Both win rates are 50%.
- With the isolated cut at 13, the working order still fills at 49 at
  time 14 under its old limit. The amendment takes effect at 16. Its
  remaining fill at 18 is 53 and its acknowledgement arrives at 22.
  The pooled-cross cut at 14 retains the already booked intermediate fills.
  Both books finish with cash counts 36 and 105, net PnL −134 and fees 6.
- A carried cancel retires the reserve at effect and keeps the
  remaining position open. Later liquidity produces zero additional fills.
  The other owner remains the only closed action.
- One of two lots in an opportunity at 11 is already spent at the cut.
  If the opportunity remains valid at arrival 14, the first IOC fills
  the one remaining lot at 60 and the second gets zero. When it is stale,
  both get zero. Client reports and native cash and positions match the
  continuous run in both cases.

## Local qualification

- 6 current focused source cases and
  647 installed cases passed. All nine
  working order cases ran on the final wheel pair.
  The installed roster includes 20
  controls for /94 FOK and /95 depth definition changes.
- Four cold checkpoint restores passed. Three cover imported working
  spot and amendment branches. The previous /135 terminal-only checkpoint
  also restores with the current pair. A mixed run with the old native
  wheel explicitly refuses the new capability.
- The changed Rust engine passed 1,095 tests
  with 12 ignored. Intermediate build
  and fixture failures have retained receipts.
- The final native-only correction reused both verified core wheels.
  The direct and sdist-derived core wheels matched byte for byte. The
  rebuilt wheel's independent offline installation verified RECORD and
  imports in 6.44 seconds.
  Architecture and documentation passed. Cleanup reclaimed
  362,024,960 filesystem bytes.

## Remaining scope

General outcomes and restore, native depth and queue handoff, arbitrary
pending placement or maintenance actions, product/strategy/package
compositions and native margin, partial, async, FX and hedge generally
remain open. Q121-16.7 and 16.8 remain open. The historical Rust case still
lacks boundary evidence. Nautilus stays opt-in for owned stops. OHLC and
OLHC are declared model paths. CI and release await approval.

[Machine-readable result](modeled_working_handoff_result.json).
