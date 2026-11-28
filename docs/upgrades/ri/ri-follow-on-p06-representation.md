# RI follow-on phase 6 — Regime response estimands and representation

The existing report owner exposes `ResearchDecisionReport.compare_regime_representations`
for a registered development study. Entry RI `87e5d09` and terminal
Q121 /56 `cfdb48f` combined with the phase code in candidate
`3a778aa`. The isolated plan joined disjoint RI and Q121 hunks.
The order correction belongs to Q121 and the response reader uses the
existing QMS numeric solve and APF paired-group resampler.
[Approved phase](../../../upgrade/implement.md#ri-follow-on-p06-representation) ·
[Guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) ·
[Machine receipt](ri-follow-on-p06-representation.json)

## Registered controls

The 48 ordered groups give 24 eligible training and 24 matched
evaluation targets, one eight-unit forward window and one additive
decimal-return contract. The features are available at their original
cutoff. Training targets mature by clock 249, the fit cutoff is 250,
the fitted estimate is ready at 251, and the first evaluation origin
is 270. The initial fixture recorded 270 in its headline and used
250 in its roster. A new version with an explicit 20-unit evaluation
clock correction was hashed before either response control ran.
Original target values, roles and order stayed fixed. The probability
arithmetic had already run independently.

The positive control uses a signed interaction of the exact two source
features. Neither source feature has a marginal linear effect in
the balanced sample. The labels arm gives the fixed-penalty learner a
coordinate for that interaction. The shift-by-block null preserves
support and changes the target pattern.

| Arm | Input columns | Positive MSE | Positive concordance | Null MSE |
| --- | --- | --- | --- | --- |
| A | Intercept only | 0.0004 | 0.50 | 0.0004 |
| B | Both full-source features | 0.0004 | 0.50 | 0.0004 |
| C | Signed interaction | 4.25125 × 10⁻⁸ | 1.00 | 0.0004 |
| D | Full features and interaction | 4.25125 × 10⁻⁸ | 1.00 | 0.0004 |

Concordance uses 144 comparable pairs and assigns half credit to
ties. All null contrasts are zero. Positive C−B changes MSE by
−0.0003999575. With homogeneous loss differences across those
groups, the 90% family-adjusted interval has equal endpoints.
The interval resamples 256 paired block draws of four ordered groups
conditional on the fixed fits. Grouped inference is unavailable when
the registered support is incomplete.

Renamed or duplicated aliases keep the same semantic identity, fit,
predictions and comparisons. A target released after the fit cutoff
cannot change the fit. Changing a future suffix leaves the historical
prefix unchanged. The ledger retains failed and missing targets and
features after their original origin cutoff. The plant has two
synthetic economic scenarios at +0.002 and −0.003 in decimal-return
units, with a third scenario unavailable. This range describes the
two supplied assumptions.

The Bernoulli control reproduces fractional means 0.68 and 0.32 and
overall mean 0.50. At probability 0.8, the naive weighted prediction
is 0.608. Both the finite-cell conditional mean and the explicitly
assumed latent model yield 0.8. Each value retains its own estimator
semantics. The fixed interaction study uses a deterministic
representation and separate matched return targets.

## Verification and scope

Source, the direct wheel and the wheel rebuilt from sdist each pass
160 scoped cases. All three control payloads are byte-identical.
The historical Q121-16.2 source pin failed on the current
`endpoint.py`. Its two logs are kept, including the first rerun
whose test selector missed the historical node. An independent
structural check confirmed all six public accessors against exact
terminal /56 source bytes. The initial synthetic permissions
fixture was also corrected to exercise the response entry point
with a denied policy. The historical failure was retained.
Cleanup verified 39 and 90 protected paths, observed +552,960 and
+117,071,872 free bytes and left zero disposable scratch.

The exact public request fixture is constructed in the test
`report_inputs` helper. It contains a frozen model plan, catalogue
witnesses with exact role and covered clocks, a label record linked to
the plan hash, and a registered scenario table.
[Public API](../../diagnostics/FOLD_DECISION_REPORTS.md#develop-a-regime-response-comparison) ·
[Runnable regression fixture](../../../tests/diagnostics/test_regime_response_study.py)

## Remaining work and owners

- RI-03 and RI-07 own broader transform and target qualification,
  fit-procedure uncertainty, and actual matched feature coverage
  for funding, liquidity, breadth or longer histories.
- The study and reviewer own actual policy outcomes and independent
  confirmation. The sealed C0/C1 confirmation receipt retained zero
  outcomes and zero looks.
- Q121 owns execution assumptions and original telemetry. The two
  scenario outcomes are synthetic controls.
  The /56 terminal retains 15,988 missing and three changed inherited
  paths with the original custodians.
- The completed local scope requires no additional approval. Phase 7
  is covered by the recorded advance approval. Holdout, new replay,
  CI, merge and release have separate approval gates.
