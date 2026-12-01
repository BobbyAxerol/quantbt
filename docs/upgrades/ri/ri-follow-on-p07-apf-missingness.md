# RI follow-on phase 7 — APF common sample, missingness and crowding

`QuantBTDiagnostics.compare_regimes(include_cohort_audit=True)` adds a
coverage audit to the existing same-capital APF comparison. The versioned
audit keeps the exact common return mask, scheduled state counts and
each sleeve's valid closing exposure samples. The APF CLI accepts the
same option in its request. Existing requests reproduce their committed
dossiers byte for byte.
[Approved phase](../../../upgrade/implement.md#ri-follow-on-p07-apf-missingness) ·
[Public API and CLI](../../diagnostics/RI_APF_DOSSIER.md#common-sample-coverage) ·
[Guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) ·
[Machine receipt](ri-follow-on-p07-apf-missingness.json)

## Original archive and independent controls

The sealed three-sleeve archive uses 100 USD of opening capital and
baseline weights of 0.5, 0.5 and 0. It has eight eligible return
intervals, one unknown state, and three manifest-declared lineages.
Closing exposure observations are absent on all three sleeves. There
are no source-linked collateral or venue factors. The original
within-state A baseline cutoff is −0.00852962. Its full observed
baseline stress cutoff is −0.00354609. The candidate mixture's own
ES minus baseline own ES is −0.00197872. Each value uses its declared
common sample and tail construction.

| Registered stress control | Full calendar | Calm | Stress |
| --- | ---: | ---: | ---: |
| Scheduled intervals | 100 | 90 | 10 |
| Common eligible returns | 90 | 90 | 0 |
| Excluded returns | 10 | 0 | 10 |
| Candidate valid closing exposure samples | 90 | 90 | 0 |

The two incumbent sleeves each retain ten valid stress exposure
samples, including five active and five flat. Their stress exposure
coverage survives the candidate valuation outage. The candidate has
ten stale closing observations. The stress tail threshold is null
and the crisis inference gate reports missing common coverage.
A control with an absent decision clock mark retains two unknown
state intervals instead of assigning either missing label.

The common population covariance separates within- and between-state
components. An independent eight-period control preserves a negative
sleeve variance contribution and reconciles contributions to total
volatility. The existing risk reducer rejects an indefinite matrix
assembled from incompatible pairwise correlations. Signed risk and
tail outputs describe the funded hypothetical mixture on its observed
cohort. The two incumbent aliases in the stress control share a
declared lineage and sum to the full incumbent baseline weight.

## Verification and owners

Entry RI `7b9f13c` and terminal Q121 /56 `cfdb48f` compose as
candidate `adf2ef8`. The only shared tracked path is the unified
plan, with separate hunks. APF retains the normalization, tail and
mixture contracts. RI owns coverage and interpretation. Q121 owns
physical collateral, venue and joint risk facts, including pending
margin work.

Each of source, the direct wheel and the wheel rebuilt from sdist passes
89 cases. That includes the actual CLI and reopened audit. Four prior
export members match exactly, as do the new audited archive and stress
control across all three targets. Cleanup verifies 108 protected paths,
observes +120,311,808 free bytes and leaves zero scratch. The intake
erratum records a misspelled report path corrected before execution.

- RI/APF own future fractional-state coverage and qualified factor
  joins. Original stress outcomes, collateral and venue factors remain
  open with the data and native owners.
- Actual joint execution and native risk remain with Q121 and the
  execution owner. The comparison used zero financial replays.
- Q121 and original custodians retain the inherited missing and changed
  artifact inventory. The verified local scope needs no additional
  approval. Phase 8 has advance approval. Holdout, new replay, CI,
  merge and release remain separate gates.
