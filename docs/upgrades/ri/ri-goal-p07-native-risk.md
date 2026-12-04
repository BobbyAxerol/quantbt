# RI-09 native risk samples and APF size compatibility

Phase 7 verifies eight original risk observations across four gross
linear native lifetimes. Each prefix and restored suffix shares an
exact stream root and uses committed carry marks and FX. Samples
occur at owner frontiers 9 and 15. Between those frontiers the risk
timeline has no observed sample.
[Plan](../../../upgrade/implement.md#ri-next-p07-risk)

| Original physical scope | Eligible collateral, maintenance, shortfall at 9 | At 15 |
| --- | --- | --- |
| Recovered cross pool 77, accounts 0 and 1 | 296, 300, 4 | 153, 150, 0 |
| Recovered isolated account 0 | 114, 240, 126 | 56, 90, 34 |
| Stale cross pool 77 | 296, 300, 4 | Unavailable |
| Stale isolated account 0 | 114, 240, 126 | Unavailable |

The original reports supply the values in risk currency ID 0, the
profile IDs, revision, scope, validity and stale-FX issue. Free cash
retains its per-account and original-currency count. Pool health
uses the pooled value. No cross-member margin is inferred. The
two observed points support sampled values and sampled minima.
The producer carries no shock paths in these snapshots.

The APF return-mixture dossier keeps sizes 0, 0.1 and 0.2 with no
matching original native telemetry, and the cap still blocks 0.7.
The observed zero shortfall above is a native value for pool 77.
The APF size comparator needs an exact portfolio, capital, clock and
size binding to claim native risk.

The synchronized Q121 /51 source, direct wheel and sdist-rebuilt wheel
each passed 25 controls. Their native observation reports are
byte-identical. No engine or account replay was started. The first
read rejected a mistaken lookup of the modeled receipt schema.
Its log is retained. Cleanup verified 67 paths, left no scratch and
freed 104,017,920 bytes.
[Machine receipt and native field provenance](ri-goal-p07-native-risk.json)

**Debt and gaps.** Q121 and the APF study owner own the scoped
same-capital size roster and underlying telemetry. Q121 owns scenario
and shock authority for the exact profile. The unsampled intervals
remain unobserved. Steps 32–34 are partial where those facts are
required.

**Review.** No further approval is needed for the verified original
snapshots. Phase 8 has advance local approval.
