# Closed action FX from an original durable financial request chain /41

The existing public native fill replay and durable financial stream use one
declared physical action with a foreign-settled linear position. Two lots
open at 100. The actual funding entitlement and original payment retain two
lots. The official product fixing is 110. An observed payment of 15 is
followed by a fill correction to one lot, a revised entitlement of 10 and
an explicit recovery of the excess five. The final spot sell converts the
entire remaining foreign cash at 3.

Reporting cash starts at 1,000 and the foreign opening value is 20. The
original funding moves −5 foreign counts and the optional observed funding
correction adds −1. Vintages use observed rates 2.5 and 2.6. After actual
product receipts, recovery, conversion and both fees, reporting cash
ends at 1,043 or 1,040 for action net +23 or +20.

For a distinct fresh-process restore, keep the original root before the
payable settles. The checkpoint must restore the entire 1 MiB caller,
foreign cash 20 and payable 5. The successor may add only its own later
funding correction, actual recovery and conversion. The before-admission
chain has to prove the supplied original requests in exact order. Reject
omitted, changed or swapped manifests, and require a finalized action.

One worker, one offline core wheel/sdist build and the same native wheel
from /40. Bound the source/installed owners and preserve native books before
testing reports. Cleanup considers only `corrected-funded-fx-product-41/scratch`.
Preserve original paid claims, native FX and ledger outputs, checkpoints,
failures, exact artifacts, old consumers required for reproduction and
offline dependencies. CI, release and defaults await separate approval.
