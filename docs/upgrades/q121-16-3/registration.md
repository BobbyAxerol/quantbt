# Q121-16.3 Local Registration

Entry: `e4d4584b827bd53619a8f767dc0fc2f721b72d37`, branch
`feat/v1.2.1-economics-apf`; core/native candidate `1.2.1 / 0.4.4`.
Status: **APPROVED_LOCAL / CONTRACT_AND_DATA_ADMISSION_IN_PROGRESS**.
This registration is not an execution receipt or a financial-WFO certificate.
The unrelated historical owner edit in the unified plan remains untouched.

## Authority And Dependencies

Follow [the approved phase](../../../upgrade/implement.md#q121-16-3), guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[05](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[12](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[integration41](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-integration),
[meta guide](../../../upgrade/QUANTBT_1_1_1_META_SELECTION_AND_SAMPLER_MODULE_GUIDE_V1_1_VI.md)
and [Mode5 guide](../../../upgrade/QUANTBT_MODE5_UPGRADE_V1_DIAGNOSTICS_FIRST_GUIDE_VI.md).
Architecture ownership, strategy/engine separation, schedule ADR and cleanup
rules remain binding. Reuse the existing native financial owner, canonical
observations, reporting reducers, preparation/evaluation SPI and sampler bridge.

The owner approved these additional decisions on2026-11-08UTC:

1. Independent candidate/forward accounts versus continuous deployment state;
   no implicit terminal flatten or debt removal; W3 unchanged reset-flat.
2. Versioned daily financial scorer and exact-only flow normalization.
3. Bounded public historical pack acquisition; admission/hash/clocks before
   study. Unknown publication/borrow/credit facts remain modeled or blocked.
4. Hybrid P-CARRY profile: real prices/rates, explicit malformed/missing spot
   gaps and modeled availability/rules/fees/credit; not venue calibration.
5. Explicit opening/closing/first-action clocks; closing valuation/passive
   economics remain, no closing decision/order or backdated computation.
6. Public channel/ATR and funding-lookback recipes and the single bounded
   May2024funding supplement for May1closing only; no suffix into signals.
7. Opt-in undefined IS pruning only for ZERO_VARIANCE/INSUFFICIENT_SAMPLE,
   preserving attempt/status/reason/evidence. Forward and all other financial
   invalidity are not pruning-authorized.
8. Funding preserves exact source calc_time, including millisecond offsets;
   modeled entitlement/payment use that instant, not a rounded00/08/16clock.
   Records after an account close belong to the next interval. TheMay1closing
   supplement is exactly timestamped00:00. Required references use prior closes.
9. P-TA retains its approved grid and uses existing opt-in finite nonpositive
   price pruning during IS search. No clipping, finite zero score or discarded
   attempt; all other exceptions remain fatal.
10. After the730Dcarry pilot hit300seconds, the owner approved a narrow native
    FX/mark observation specialization avoiding unrelated lifecycle-state clones,
    exact differential/rollback/retention checks and a new local0.4.4candidate.
    This is not a version/ABI change, economics waiver or Rust-wide rewrite.

See [financial contract](financial_wfo_contract.md). Source mapping and reuse
limits are recorded in [qualification map](qualification_map.md).
The exact public recipe/ranges, windows, data clocks and work forecast must be
registered before their financial runs; approval above is not a fabricated
data-admission PASS or permission to silently change a statistical contract.

## Resource And Cleanup Inventory

Initial available bytes:14,821,261,312; free inodes:6,217,275.
One serial build/test owner and one numeric thread. Initial financial worker
count one; at most two only after measured admission under the same total cap.
Owned RSS<=2GiB, scratch<=4GiB, retained<=64MiB, reserve>=5GiB beyond forecast,
free inodes>=10,000. Forecast incremental peak<=4GiB; recheck before execution.
No modification of the primary environment or unapproved dependency install.

Lane: `.maturin/q121-16-3/attempt-001`. Eligible reproducible ignored scratch
children, only after host PID/cwd/fd/maps checks: `cargo`, `native-import`, `native-import-v2`,
`pytest`, `numba`, `hypothesis`, `matplotlib`, `download-staging`.
No other path is deletion-authorized by this inventory. Historical artifacts,
scientific/private inputs, source pins, logs, receipts and necessary normalized
market facts are protected. Reuse the16.2exact native artifact only after hash,
source/capability and restored-import checks; a cleaned staging site is not
an installed consumer. Build only if the approved production changes need it.

For acquisition, register a bounded source/date/object list and byte ceilings
before download. No secrets/API keys, dataset acquisition in a scorer, implicit
continuation after source/hash mismatch, or dependency on live mutable endpoints
inside execution. Keep provenance and required normalized facts; clean only
reviewed inactive redundant staging, never the sole evidence copy.

## Ordered Acceptance

1. Contract/source/data admission; freeze recipes and independent oracle inputs.
2. Typed financial WFO boundary, strict unsupported combinations, direct scorer
   and independent numerical/accounting controls, then native state boundaries.
3. Existing-route modes/schedules, four exposed sampler recipes and mature
   same-pool off/shadow/active parity; actual fit/rank and positive controls.
4. Fixed-candidate public pilots, resource forecast, then registered long
   P-TA/P-CARRY studies with128attempts/fold and representative Mode5control256.
5. Exact-source regression, scoped source-contract successor where necessary,
   reporting, retained failures, host cleanup, receipt and local commits.

No premature optimization study, reduced panel/maturity/trial count, retuning
from outcomes, second account engine, independent-capital equity stitching,
automatic full-WFO recovery, CI/push/release or later subphase activation.

## Approved Public Study Continuation

The owner subsequently approved [the real-study calendar/budget](public_study_protocol.md):
ETHUSDT1h2020--04/2024, rolling730D/monthly28origins,128attempts/fold,
seed731, unchangedTPE/Ridge and is_subperiods1;128/256formal work is admitted
only after public recipe tests and fixed-candidate resource pilots. Original
registration statements above remain historical; this amendment is not a
financial-study PASS or a waiver of actual maturity/activity/calendar support.
