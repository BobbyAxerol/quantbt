# Working linear corrections without an existing financial hold

Ordinary reduce-only orders with a profitable eligible limit and zero fees can
require no native cash reserve. The original audited event-driven orders route
keeps a valid working order with one original fill and zero hold. It refuses a
same-quantity reprice, an increase in executed lots and a complete bust for
both long and short positions because the old order lacks a reservation ID.

The proposed native owner must recompute the current resource requirement on
the corrected position, retaining an empty reserve when the model requires
zero. A nonempty requirement must fund an actual native reservation in the
same transaction as the financial correction and order update. Preserve the
current checks for owned reducible lots and for existing reservation identity.
Keep original and revised facts, receipt clocks and suffix work distinct.
CI and release remain held.
