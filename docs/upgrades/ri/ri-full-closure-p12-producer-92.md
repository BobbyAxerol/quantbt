# RI-12 — Q121 /92 terminal-order timing handoff

Q121 `4f7adae` follows `3af7944`. The native recorded-order route now
requires proven economic priority for a fill claiming the same instant
as an already filled terminal order. A later bust and a delayed report
do not establish that priority. The qualified earlier execution keeps
the original native accounting. Q121 owns the ordering, preserved
execution and checkpoint semantics. RI uses the existing public core
and stream routes.
[Q121 producer report](../q121-16/RECORDED_FILLED_TERMINAL_FRONTIER_REPORT.md) ·
[Machine receipt](ri-full-closure-p12-producer-92.json)

The exact current native binary introduces
`order_recorded_filled_terminal_frontier_v1`. The earlier native pair
refused both direct recorded and empty recorded stream ingress.
The Q121 proof covers 121 cases and eight original checkpoint outcomes
per producer role. Uncertified pending fills are refused and an
uncertified processed packet blocks publication on restore. A valid
processed packet restores with zero repeated fills. The RI readback
authenticated 43 paths and used zero scratch. It did not start an
account or open a holdout.

RI installed acceptance still needs its affected source, direct wheel,
sdist-built wheel and mixed-native controls. Carry /91 V6 preflight and
receipt scope forward with the /90 revision frontier and the exact
canonical RI reports. Coarse history without original ordering authority
remains gated, as do the common scientific and delivery decisions.
