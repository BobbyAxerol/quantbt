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
