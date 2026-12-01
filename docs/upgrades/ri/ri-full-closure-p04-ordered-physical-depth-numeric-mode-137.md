# RI Phase 4 — Physical drawdown under strict numerical policy

The exact /137 reader roster warns on the existing Quick deficit-overflow
fixture. A separate readback from RI `ccf9395` tests the same synthetic path.
The opening mark is `1e-300`, the funding boundary is `-1e100` and the
terminal physical NAV remains `1e-300`. With the standard overflow warning
policy, Quick preserves the terminal NAV and the blocked investment interval.
The canonical APF physical drawdown is unavailable with reason
`NUMERIC_OVERFLOW`.

Under `numpy.errstate(over="raise")`, the public Quick read stops with
`FloatingPointError` in the shared `scan_ordered_mark_depth` call from
APF normalization. A regular scale `[100, 80, 110, 99]` still returns 20%
under the same strict policy. The test preserves the caller's settings.

Q121 owns the shared ordered depth reducer. RI owns public reader and
typed availability verification. A coordinated fix needs agreement on
the shared result, then regression for the representable domain, terminal
NAV and unavailable depth on APF, Quick and the affected installed routes.
The fixed arithmetic, pipeline and outcome scope of /137 remains recorded.
The probe rehashes four sources, has zero scratch and makes zero account
executions or holdout looks.
[Machine receipt](ri-full-closure-p04-ordered-physical-depth-numeric-mode-137.json) ·
[Earlier investment boundary qualification](ri-full-closure-p04-investment-boundary-domain-121.md) ·
[Installed /137](ri-full-closure-p12-installed-modeled-placement-137.md)
