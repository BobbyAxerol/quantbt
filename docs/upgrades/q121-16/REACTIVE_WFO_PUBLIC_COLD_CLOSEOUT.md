# Reactive WFO Public Controls: Cold Accounting And Closeout

18 November 2026 UTC. All twelve registered calls finished, and the original
cold parity audit passed. No account is repeated. Under the existing completion
authority, add a final cold arithmetic check of the 32 retained audit accounts,
then host cleanup and publication custody. The original source seal, native
artifact, output bounds, 13:00 UTC stop and 1,200 command seconds remain unchanged.

Reconstruct each audit path from opening 20,000, signed actual fills, actual
funding cashflows and the original synthetic closes. Independently check
next-open +1/+5 fill bars, one-unit quantities, 1 bps slippage, 4 bps fees,
net quantity, gross initial margin /3 and maintenance margin x0.005.
Arithmetic recombination tolerance is 1e-9 account-currency units; raw financial
parity remains bitwise/exact. This reconciles funding cashflows but does not
independently certify the schedule/rate computation from those same cashflows.
No profitability, robustness, timing speedup or whole-WFO completeness claim.

Code/tests live only under the ignored lane's `finalization` subdirectory,
sealed separately after the financial writers are closed. Pure negative tests
precede cold readback. Keep every original output/error, metadata and prelaunch
FAIL. At most 120 seconds per cold command, within the original 600 source/
1,200 combined command caps and 180-second final allowance. No native execution,
optimizer, build, network, CI or release. Cleanup inventory is still only the
registered lane scratch; use host ownership checks and two bounded protected
hash passes, preserving the exact current source/document preimages.

Post-runtime measured retained allocation is 4,837,376 bytes and staged scratch
6,217,728 bytes. Prospectively reduce only the remaining publication/Git forecast
from 8 to 4 MiB for this cold tail (small text/index plus local commit); retain
8 MiB retained and 8 MiB scratch caps and the full 5 GiB reserve. No financial
work remains and the original larger forecast is not relabeled a failure/PASS.
