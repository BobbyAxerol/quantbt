# APF Evidence Qualification

Status: QUALIFIED_LEVEL_R

| Run | Return Status | Total TWR | Investment DD | Next Inputs |
| --- | --- | --- | --- | --- |
| a | SUPPORTED_RETURN | 0.192875 | 0.013976 | none for Level R |
| b | SUPPORTED_RETURN | 0.466035 | 0.003 | none for Level R |
| candidate | SUPPORTED_RETURN | 4.07677 | 0.002 | none for Level R |

Physical funds, unit NAV, exposure and replay eligibility remain distinct.

- Q121-13 qualifies evidence and returns only, not Q121-14 dependence/contribution/replay.
- Level E requires exposure evidence; Level X requires separate replay qualification.
- No score, alpha, account, allocation or source archive is mutated.
- Mode 5 full-sample calibration remains retrospective, not strict OOS.
- Source attestations establish declared provenance, not truth of external records.

## APF Research Dossier

QUALIFIED_RESEARCH_DOSSIER_NOT_AUTOMATIC_APPROVAL

| Size | Comparator | Delta Mean / Period | Delta DD | Verdict |
| --- | --- | ---: | ---: | --- |
| 0.00% | new_minus_cash | 0 | 0 | INCONCLUSIVE |
| 0.00% | new_minus_p0 | 0 | 0 | INCONCLUSIVE |
| 5.00% | new_minus_cash | 0.0002125 | 0.0001 | MATERIAL_GAIN_WITHIN_SCREEN_SCOPE |
| 5.00% | new_minus_p0 | 0.000175 | -0.0001 | MATERIAL_GAIN_WITHIN_SCREEN_SCOPE |
| 10.00% | new_minus_cash | 0.000425 | 0.0002 | MATERIAL_GAIN_WITHIN_SCREEN_SCOPE |
| 10.00% | new_minus_p0 | 0.00035 | -0.0002 | MATERIAL_GAIN_WITHIN_SCREEN_SCOPE |

Support: 256 aligned observations; 32 time blocks; 3 declared lineages (not independent experiments).

### Dependence And Stress

| Reference | Pearson Simple | Pearson Log | Spearman | MI (nats) | Joint Loss Frequency | Tail Co-exceedance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| a | 1 | 0.999998 | 0.972071 | 1.40815 | 0.25 | 0.76087 |
| b | -0.543928 | -0.54436 | -0.784229 | 1.38968 | 0 | 0 |

### Frozen Fit And Economic Scope

Fit cutoff: 11059200000000000 UTC ns; training observations: 128.
Allocator: inverse_vol; weights: [0.153009687409354, 0.5409709377719392, 0.3060193748187068]; residual cash: 0.0.
Risk estimator: sample_ddof1_shrink_diagonal_v1; status: PSD.

Factor/replication status: TRAIN_FITTED_DESCRIPTIVE_NOT_ALPHA_EDGE
OOS R2 versus frozen train mean: 1.0
Signed coefficients: [0.0040000000000001215, 0.4999999999999978, -2.637088715908467e-14]

All grid attempts are retained; none is automatically selected.
Cash dilution is a separate comparator. Return mixtures are not shared-account replay.
Intervals are paired-block frozen-outcome uncertainty, not learning-procedure uncertainty.
Factor intercept and in-sample fit are not alpha-edge certificates.

### Required Next Evidence
- Supply per-leg exposure/order/venue/collateral records for detailed footprint/capacity.
- Supply actual shared-account replay for executable conclusions.
- Learning-procedure uncertainty requires a separately registered refit experiment.
