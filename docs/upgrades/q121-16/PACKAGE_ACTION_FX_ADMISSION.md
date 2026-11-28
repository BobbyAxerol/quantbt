# Observed FX and native package completion /43

Exercise the existing audit-mode Rust orders endpoint with two disjoint
physical owners and a before-execution `FinancialActionPlanV3`. Each owner
runs a native sequential client package with two partial buys, an exit and
a final spot conversion of its foreign cash into reporting currency. Retain
all seven cash buckets, market, matcher, report and native event records.
Record the original endpoint and its FX report failure before editing.

Both accounts start at 1,000 reporting currency and 250 foreign currency.
The original FX basis 2 values each opening account at 1,500. Each entry
charges one foreign unit. The quote observed at 19 is 2.5. The two exit
fees are 2.20 and 1.80 foreign units. The two real spot conversions at 30
produce 531.60 and 452.40 reporting currency. Final reports arrive at 33.
A later FX rate of 5 at 32 does not change the earlier cost fixings.

A static snapshot at 31 must report zero closed actions despite complete
actual cash conversion. At 100 the completed actions must report +31.60
and −47.60. Combined net is −16, win rate 50%, and allocated fees are
9.50 and 8.50. A fresh process restores the pending actor feedback and
1 MiB caller state. The later generation records the new FX observation
and terminal knowledge without creating another fill. Exact original
request admission, order ID, account ownership, exchange dispatch and
economic/available clocks must support every foreign cost.

Use one offline core wheel and sdist build and reuse the exact native
artifact from /42. One worker with a 256 MiB cap each for retained scope
and reproducible scratch and a 5 GiB free-space floor plus remaining
budget. Preserve original failures, request packets, ledgers, logs and
artifacts. Only the exact inactive `package-action-fx-43/scratch` is in
this run's cleanup roster. CI, release and defaults await approval.
