# RI Phase 4 — Investment boundary numeric domain

A funding boundary with finite physical NAV could overflow when
converted to unit NAV. Positive underflow could instead become a zero
unit mark and leave the interval incorrectly marked exact. The shared
APF unitization routine now checks the same numeric domain on both
sides of the boundary. For an invalid unit value it reports
UNITIZATION_NUMERIC_DOMAIN. The canonical panel and public Quick keep
the measured physical NAV and the earlier valid return and drawdown
prefix. The affected interval's unit NAV, simple return and log return
are unavailable.

The three public controls cover positive overflow, deficit overflow and
positive underflow. Both overflow controls previously halted report
creation, and the underflow control previously returned an exact
normalization. The corrected source passes 144 tests across Quick,
APF, independent returns and WFO metric consumers. The historical
Q121 exact-source inventory assertion failed on the different RI
worktree. The focused rerun deselected that assertion and retains the
first log. The deficit control still emits a NumPy warning for
unrepresentable physical drawdown. The warning is in the separate
physical metric and makes no claim about the earlier investment prefix.

Cleanup verifies 12 protected hashes, observes 503,808 additional free
bytes and leaves zero scratch. The current producer scope is Q121 /121.
This change is confined to shared unitization and the RI fixture. Q121
and OMA had no edits in these paths. Phase 12 owns the installed
recheck, with broader funded profile and original evidence gates open.
[Machine receipt](ri-full-closure-p04-investment-boundary-domain-121.json)
