# Regime Intelligence Quick Preflight

`QuantBTDiagnostics.preflight_quick` is an opt-in, read-only qualification step
for one completed account and one caller-published regime axis. It returns an
immutable `Record` describing which requested outputs have the evidence they
need. Metric calculations use the canonical account owner,
`QuantBTDiagnostics.prepare_returns`. Use [Quick metrics](RI_QUICK_METRICS.md)
to compute the supported state views. Use the [Quick dossier](RI_QUICK_DOSSIER.md)
to render and export them with their coverage. [RI-02 plan](../../upgrade/implement.md#ri-02)

## Inputs And Rights

Use an exact APF `RunKey`, `APFPlan`, one `QuickContextV1` and a current
`AccessPolicy`. For a completed-close trend-efficiency context, use the
[Quick tape producer](RI_QUICK_EFFICIENCY_TAPE.md). Built-in in-memory,
directory and trusted resolver sources
authorize the pinned account manifest and its declared source revisions before
loading its tables, including duplicate archive copies. Both plan and policy
must permit the account at the requested cutoff. Quick accepts descriptive
and independent-validation use. Account evidence roles remain in the plan
metadata. `strict_OOS` requires independent-validation access, and `holdout`
requires its own holdout access.

The permissions registry should grant the actual sealed account manifest
identity and one `QuickSourceAccessV1.bind(...)` identity for each of its
declared source revisions. The revision binding includes the account identity,
source ID/revision, role, interval and readiness. A source-revision
correction requires the corresponding current grants. Each published
`QuickStateV1` declares its registered dependency witnesses. The publisher
provides the complete dependency closure. `QuickContextV1.witness(row)`
binds the state to its axis and scope as well as to the dependency identities.
Grant only the matching publications and source dependencies. A hash is a
content reference and requires a grant from the existing policy owner.

```python
from quantbt.diagnostics import DirectoryEvidenceSource, QuantBTDiagnostics

# plan, run, current_access, account_source_access and published_context
# come from the registered evidence and access configuration.
service = QuantBTDiagnostics(DirectoryEvidenceSource(archive_root))
preflight = service.preflight_quick(
    run=run,
    plan=plan,
    access=current_access,
    source_dependencies=account_source_access,
    context=published_context,
    path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION",
    outputs=("QUALIFICATION", "STATE_NET_PNL", "EPISODES", "CLOSED_ACTION_RECOVERY"),
)
decisions = preflight.data["outputs"]
```

The content identity binds the pinned account, plan and selected state
publications. The usage identity binds the current policy and cutoff to the
dependencies used. Call preflight with the current policy after a reload or
before reuse. A stored or displayed preflight record cannot authorize a
consumer on its own. Existing non-Quick diagnostics keep their own usage
contracts.

## Timing And Output Scope

A state observation has a start, end, revision-known time, delivery time and
sequence, and an exclusive expiry. Use a shared producer microstep order when
the state delivery and account mark occur at the same instant. The
`START_ASOF` binding admits delivery keys strictly earlier than each period's
opening mark key. A completed 4h or 8h observation first becomes eligible
after its recorded delivery. Corrections apply at later eligible openings
and preserve the underlying observation interval and expiry. Before delivery
or after expiry the label can be `UNKNOWN`. No earlier state is restored when
the latest one expires.

The approved tuple uses a sealed continuous physical account, an explicit
no-external-flow attestation, a single currency/numeraire and capital
segment, and the complete observed UTC valuation grid. Unsupported
flow-enabled, FX, reset and incomplete valuation cases have reason codes.
Score-only evidence cannot supply an account path. Missing closed-action
rosters affect the action output only.

`compute_from_existing` indicates that the input meets the structural
preflight. The canonical panel still owns row-level validity. For example,
with NAV `100→0→0`, the terminal simple return is −1 and the monetary loss
is −100. The terminal log return and the following zero-denominator return
are unavailable. Preflight leaves those distinctions to the canonical owner.
It never creates interim valuations, runs a strategy or changes retention.
