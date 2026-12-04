# APF Research Registration Classification Contract

Prospective source amendment under the continuing completion authority, within
existing A121-17/Q121-16.8. The one pre-patch source-public call retained in
revision-attribution-01 confirms missing explicit caller-history classification;
it is not a financial defect or an economic-benefit test.

## Additive Contract

Add one immutable `APFResearchRegistration` value containing the original typed
recipe, optional mandate/baseline, registration ID/clock, review clock, optional
first-outcome-access clock and prior-result identity/revision reason. Its nested
choices are immutable existing types. Registration freezes choices; it does not
authenticate a human's claim or prove independent OOS. Do not infer unknown
access times, auto-fit, auto-retune or maintain hidden process-global history.

Public `.apf(..., research_registration=...)` accepts it only with a research
recipe. Validate type/clocks before cache use; review cannot exceed plan asof,
nor precede registration or a supplied outcome-access clock. A referenced prior
result requires an outcome-access clock and nonempty revision reason. Reject
malformed/future metadata rather than guessing chronology.

Compare the frozen/current recipe, mandate and baseline identities. Changed
choices are exploratory; with explicit prior-result/access history use
EXPLORATORY_POST_OUTCOME_REVISION. Late registration is exploratory too. Missing
access chronology remains CHRONOLOGY_UNVERIFIED on the independent
`chronology_status` axis, including when choice status is exploratory. Known
access is still only DECLARED_ACCESS_NOT_AUTHENTICATED. Matching choices registered
before declared access are REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY, never
automatically independent OOS, deployable or approved. Retain registered and
current materiality and all original results; never rewrite the original gate.

The optional classification is part of the cache/result identity and private
JSON/Markdown, with a safe public subset containing status/changed components/
chronology basis, not private protocol IDs, baseline contents or prior-result
identities. CLI accepts the same typed contract through JSON, not a second
classifier. No registration option preserves the exact existing default output,
cache key, numerical analysis and status. No new allocator/model/loss/threshold,
financial engine, sampler, account run or automatic routing.

## Verification And Invalidation

Source tests: matching/late/unknown/revised chronology; separate weight,
materiality, confidence and baseline changes; cache isolation and invalid input
before a cache hit; immutability/copy/pickle; private/public/Markdown/CLI metadata;
byte-identical default output and unchanged canonical numeric subtree. Explicit
negatives reject non-typed inputs/future or contradictory clocks and false
confirmatory/privacy claims. No training/model fit needed for new controls.

Any affected core/APF files invalidate their old artifact-source binding for
this new capability. Preserve the old distributions/receipts. A final core
producer and installed optional/default consumer proof need their own admission
after source PASS; Rust/native/accounting are not changed or rebuilt. This
source amendment does not authorize that producer or any financial execution.
All original lane deadlines/budgets remain; all failures/costs retained.
