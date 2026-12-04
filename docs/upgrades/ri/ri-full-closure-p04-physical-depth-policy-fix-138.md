# RI Phase 4 — Physical drawdown numeric-policy correction

Steps 17–20 qualify the APF physical drawdown reader on RI
`990fdfe`, Q121 /138 `fac95c0` and OMA `e91b131`. The consumer
uses the shared ordered-mark reducer with a local NumPy policy for
overflow and underflow. The existing metric gate reports unrepresentable
depth as `UNAVAILABLE` with `NUMERIC_OVERFLOW`. Underflow rounds to
the same finite depth as before. The caller's NumPy settings are restored.

All three previously retained extreme funding fixtures failed under
strict NumPy before the correction. Afterward both warning and strict
modes preserve Quick output, physical NAV, the valid TWR prefix and
the typed field status. Four synthetic controls have identical Quick
and canonical panel digests before and after, including the ordinary
signed loss with physical depth 1.2.

The first broad run also reproduced a stale serializer expectation.
The same mismatch occurred on isolated `990fdfe` source. Updating
the literal test roster to include the eight existing episode metrics
and worst-period return passes on the predecessor. The full affected
source roster now passes all 94 cases, with earlier failures retained.

Q121 retains the shared reporting and account contracts. RI owns this
consumer adaptation and the installed rerun. No competing normalization
changes were present in the Q121 or OMA checkpoints. Cleanup rehashes
29 files, reclaims 12,263,424 observed bytes and leaves zero scratch.
Producer-wide authority, original account and release gates remain open.
[Machine receipt](ri-full-closure-p04-physical-depth-policy-fix-138.json) ·
[Reproduction](ri-full-closure-p04-ordered-physical-depth-numeric-mode-137.md)
