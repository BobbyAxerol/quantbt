# Native cash for separately rounded fills /39

The existing event-driven Rust orders route uses the actual fill's settlement
quantum and configured rounding rule. The four independent reference markets
open a two-lot linear position at 100. They submit a closing order, request a
transfer, then provide two one-lot matching opportunities. Long and short
each have an adverse 0.6 move and a favorable 0.4 move per lot. The gain arm
has a fee of one per fill. Settlement uses native quantum one and half-even
rounding. Both arms need a reserve of two before the competing transfer.

At the actual split fill price, the loss arm settles two losses of one.
The gain arm settles zero PnL and a fee of one for each close. A retained
fill sequence, clock, native PnL and cash operations are required for each
control. The input and original old-native failure must remain available.
Recheck the related integer-price and isolated/cross restore controls with
the new artifact.

Use one offline native wheel build, one numeric worker and the exact
unchanged core source, wheel and rebuilt sdist wheel. Allow 1,152 MiB
scratch and 256 MiB retained with 5 GiB free-space reserve. The disposable
build/test inventory is this lane's `split-linear-reserve-39/scratch`.
The older native19 extraction is also eligible for cleanup after verifying
each file against the retained wheel, confirming the exact successor
passes, and checking for active host users. Keep rollback archives, the
current consumers and all actual books. The local acceptance gate
requires source, native, installed and cold evidence, plus scoped cleanup.
CI, release and default promotion await separate approval.
