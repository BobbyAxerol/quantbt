# Native depth across tick and price-band changes

The previous native owner cleared synthetic opportunities at definition
activation but retained the reconstructed depth book as executable. In
the control, the first order filled one lot at 100. The tick increment
then changed from 1 to 5. A new FOK incorrectly filled another old lot
at 100 because that price happened to fit the new grid. A larger FOK
reached the old ask at 102 and stopped the simulation. The old ingress
also accepted an out-of-band tail that no order visited.

The current owner invalidates the affected executable depth and queue
estimate when either the tick increment or a price band changes. It
retains prior observations, fills and cash. The next executable book
requires the existing explicit reset in a higher source epoch.
An update in the invalidated epoch cannot restore matching. An
alias-only change retains the price authority. Native ingress validates
each applied price before publishing the corresponding book or using
it for post-only or execution decisions.

The named controls use an initial fill at 100, an activation at time 4,
a new order at time 5, and an explicit reset at time 6 with a new fill
at 105. The changed-rule FOK records no fill, no fee and no additional
depletion. With a one-count fee per fill, terminal quote cash is 19793,
base is 2 and both reserves are zero. The alias-only control takes
three lots and pays three fees, leaving quote cash 19692 and base 3.
Synthetic and observed-L2 input contracts both show the same modeled
matching rule on the declared controls.

Cold restore compares the actual native dispatch order of rule
activations, accepted source-epoch resets and ordinary depth fill
causes. A clean new snapshot cannot retroactively validate a fill
already booked against the old epoch. The reader accepts an earlier
valid checkpoint and an alias-only book. It refuses the prior
working book with no valid reset and the prior books with proven
stale fills. A current checkpoint also retains the unavailable
book across restore until the new snapshot arrives.

The direct and streaming routes require
`order_depth_definition_epoch_v1` on the current native binary.
This qualifies named matching, accounting and durable controls.
General outcome, restore, native margin, partial liquidity, async
venue authority, FX and independent hedge remain open. The historical
Rust boundary still lacks evidence. Nautilus remains opt-in for owned
stops. OHLC and OLHC are declared model paths. CI and release await
approval.

Source, wheel and sdist-derived wheel each passed 124 affected tests and read five earlier checkpoints. The initial focused source run had one failing legacy test fixture. The fixture now declares the modeled immediate-match handshake so it reaches the intended effective-rule schema refusal. The source passed 3319 additional strict tests. Rust passed 1035 unit and 47 product tests, with twelve unit tests ignored. The local ownership check passed. Build and test scratch is empty.
