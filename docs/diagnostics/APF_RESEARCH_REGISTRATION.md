# APF Research Registration

Unreleased core1.2.1 candidate. This optional contract labels changes to frozen
recipe, capital mandate and baseline choices. It is not an allocator, automatic
approval, external timestamp authority or independent-OOS certificate.

```python
from dataclasses import replace
from quantbt.diagnostics.apf import APFResearchRegistration

registered = APFResearchRegistration(
    registration_id="study-v1",
    registered_at_ns=registration_clock,
    reviewed_at_ns=review_clock,
    outcomes_accessed_at_ns=first_outcome_access_clock,
    recipe=recipe,
    mandate=mandate,
    baseline=baseline,
)

# The original choices remain frozen; the new result receives a distinct label.
review = replace(registered, reviewed_at_ns=later_review_clock,
                 prior_result_identity=previous_result.identity,
                 revision_reason="Researcher revised confidence after review")
result = diagnostics.apf(
    runs=runs, plan=plan, candidate=candidate, baseline=baseline,
    mandate=mandate, analysis_recipe=replace(recipe, confidence=0.90),
    research_registration=review,
)
print(result.to_dict()["analysis"]["research_registration"]["status"])
```

The caller supplies real audit clocks/identities, not placeholders or guessed
human access times. `reviewed_at_ns` must not exceed `plan.asof_ns`, precede
registration, or precede a supplied outcome-access clock. A prior-result
identity needs that access clock and a nonempty revision reason. Invalid typed
metadata is rejected before a cached analysis can be returned.

|Status |Meaning |
|---|---|
|`EXPLORATORY_POST_OUTCOME_REVISION` |Frozen choices differ and the caller explicitly references an already accessed result. |
|`EXPLORATORY_CHANGED_CHOICES` |Choices differ without an authenticated or declared prior-result chain; post-outcome access is not invented. |
|`EXPLORATORY_POST_OUTCOME_REGISTRATION` |Registration is at/after the declared first outcome access. |
|`CHRONOLOGY_UNVERIFIED` |No first-outcome-access clock was supplied. |
|`REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY` |Choices match and registration precedes declared access; this alone proves neither independent OOS nor full-procedure registration. |

Private JSON keeps original/current choice IDs, original registration and both
materiality values. Markdown shows the classification and trade-off in threshold
interpretation. Old results/registered thresholds are not overwritten. Current
exploratory calculations retain the explicitly requested current recipe/mandate;
they are not silently recalculated under an old rule or promoted to confirmatory
evidence. Public JSON keeps the label/scope but hides private registration IDs,
baseline contents, revision reasons and prior-result identities.

The separate `chronology_status` is always `CHRONOLOGY_UNVERIFIED` when access
is unknown, even if choice status is `EXPLORATORY_CHANGED_CHOICES`. Supplied
access remains `DECLARED_ACCESS_NOT_AUTHENTICATED`. Both axes survive public
JSON and Markdown; an exploratory label does not erase missing chronology.

For the same CLI, write `registered.to_dict()` as JSON and pass
`--research-registration registration.json` together with `--analysis-recipe`.
The CLI uses `APFResearchRegistration.from_dict`, not a separate classifier.
Direct values support ordinary deepcopy/pickle and immutable nested choices.

Without this option, existing default output/cache identity and all numerical
analysis remain unchanged. Matching registration does not certify factor or
allocator fitting, data selection, joint replay, live deployment, human access
authenticity or the whole research procedure. `compare_joint_replays` retains
its own existing retrospective/registration contract; this keyword does not
add a new route there. No strategy/account is executed by APF analysis.

## Endpoint Priority Audit

`APFEndpointWeights` records caller-declared priorities for the existing
`mean_return`, `max_drawdown` and `loss_es` statistical endpoints. These are
**audit metadata**, not capital weights, a composite estimator, confidence
allocation or coefficients applied to the canonical economic verdict. In
particular, a changed vector never changes the registered materiality hurdle
or turns an inconclusive interval into evidence of no edge.

```python
from quantbt.diagnostics.apf import APFEndpointWeights

original = APFEndpointWeights(mean_return=0.6, max_drawdown=0.2, loss_es=0.2)
current = APFEndpointWeights(mean_return=0.2, max_drawdown=0.4, loss_es=0.4)
weighted_registration = replace(registered, endpoint_weights=original)
review = replace(weighted_registration, reviewed_at_ns=later_review_clock,
                 prior_result_identity=previous_result.identity,
                 revision_reason="Endpoint priorities revised after review")
result = diagnostics.apf(
    runs=runs, plan=plan, candidate=candidate, baseline=baseline,
    mandate=mandate, analysis_recipe=recipe,
    research_registration=review, endpoint_weights=current,
)
```

Each named priority must be finite, between zero and one, and the total must
be one within relative tolerance `1e-12`. Booleans, missing/extra endpoints,
nonfinite values and unknown schemas fail; no implicit normalization occurs.
`original.to_dict()` uses `quantbt.apf_endpoint_weights.v1`. Explicit frozen
weights use registration/review V2. Omitting weights, including explicit
`None` on a legacy registration, preserves V1 serialization and identity.
V1 payloads cannot contain this field; V2 payloads must contain valid weights.

A frozen weighted registration requires **explicit current weights** on every
analysis, even for a cache hit. Omission does not mean unchanged. Introducing
weights with an older V1 registration is a changed, previously unregistered
choice, never a retroactive registration. Current weights have their own cache
binding. Changed vectors with a declared prior result receive
`EXPLORATORY_POST_OUTCOME_REVISION`; absent access chronology stays unverified.

Private JSON retains both vectors and their identities; Markdown explains the
audit-only scope. Public JSON retains the classification and changed component
but hides vectors, choice IDs, registration contents and private reasons.

For CLI parity, save `current.to_dict()` as JSON and add
`--endpoint-weights current-weights.json` alongside `--analysis-recipe` and
`--research-registration`. The same typed service validates and classifies the
choices. Neither CLI nor API fits a weighted estimator from these priorities.
