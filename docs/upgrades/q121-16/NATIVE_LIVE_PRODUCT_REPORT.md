# Native live futures lifecycle /145

The audited native V6 recorded stream carries live linear futures
profiles, original fixing vintages, product trade basis and registered
future settlement inputs into a detached owner. The native expiry
transaction closes the position and retires its remaining recorded
orders. Payments discharge the actual claims and client observations
keep the original three clocks.

## Matching and accounting

The exact /144 pair refused four detached controls. Both isolated and
pooled cross now match the uninterrupted native books when fixing,
expiry and payments were registered before the cut and when expiry and
payments are learned after an already booked fixing.

- Both partially filled orders retain their opening holds. Expiry at
  economic time 16 books at 17, releases the holds, and keeps the original
  client deliveries at 20 and 21. It creates zero new original fills.
- Each expiry creates a receivable of 5. Partial payments consume the
  original claims. Final cash is 111 and 95, fees 5, funding cost 4,
  net PnL 6 and closed-action win rate 50%. Final receipts arrive at 31
  and 32.
- One case preserves the same fixing and continued schedule through two
  detached owners. A relabeled copy of a predeclared expiry fails before
  changing the input generation or the checkpoint bytes.

## Local qualification

- 38 focused controls and 763
  installed cases pass, including 20 depth
  controls from /94–/95. Byte-identical direct and sdist-derived core
  wheels share the full regression. An independent offline sdist wheel
  install and import took 6.55 seconds.
- Two new live-product packets and two sealed /144 historical funding
  packets restore on the candidate pair with original journals and clocks.
- Rust passes 1,096 tests with 12
  ignored. The architecture and documentation gates pass. Cleanup
  reclaims 312,221,696 filesystem bytes.
  The initial Python owner-roster error was corrected on the same native
  wheel. Its evidence and the first expiry-frontier refusal are retained.

## Remaining scope

Detaching at an unpriced expiry horizon before settlement books still
needs a state-only boundary with independent outcome authority. Detached
expiry receipts after booking, arbitrary product families and settlement
phases, shared strategy and package ownership, general outcome and
restore, native margin/partial/async/FX/hedge and 16.7–16.8 remain open.
The historical Rust case still lacks boundary evidence. Nautilus stays
opt-in for owned stops. OHLC and OLHC remain declared simulated paths.
CI and release await approval.

[Machine-readable result](native_live_product_result.json).
