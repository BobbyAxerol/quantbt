# Stage 3 Pending-Dust Investigation Admission

Date: 10 November 2026, Asia/Saigon.
Status: **OWNER_APPROVED_INDEPENDENT_REPRODUCER_AND_NARROW_DESIGN_ONLY**.

The owner approves independent reproduction and a proposed narrow repair of
the [shared pending-dust blocker](STAGE3_COLD_RECOVERY_REPORT.md), without
relaxing margin or changing the sealed recipe. This is not authority to patch
production Rust, rebuild/restore native code, rerun an account, spend another
pilot session, dispatch CI/push/release or start Q121-16.5.

## Work And Evidence

Read the [phase](../../../upgrade/implement.md#q121-16-4), detailed guide
[risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07),
[orders](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[family scope](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12)
and the existing [fixed-price completion limit](../q121-08/work-journal.md).

- Derive budget/fee/lot results with exact independent rational arithmetic;
  compare to original saved report counts, not a new simulation.
- Separate zero lots at reserve price from zero lots at every admissible price.
  Test the repricing counterexample and exact one-count affordability boundary.
- Prove the no-op completion projection only within the existing fixed-price,
  fixed-order subset contract; test capacity and unchanged risk decisions.
- Read the actual reservation, candidate-preview and per-fill guard paths.
  Do not assume a dust budget is still reserved when its required resources
  are already zero; do not create or free money in the proposed repair.
- Deliver an implementation/test design, alternatives, limitations and a
  prospective native/build/pilot gate. A pure reference is not a Rust parity
  or public-route acceptance certificate.

## Budget And Cleanup Inventory Before Execution

Use one worker/numeric thread, RSS <=2 GiB, at most300 seconds incremental
tests/analysis/cleanup; preserve the original cumulative <=1,200-second ceiling
and all old costs. Add a conservative five-second read-only admission charge.
Scratch <=32 MiB, whole-phase retained <=128 MiB, forecast increment <=4 MiB;
disk reserve >=5 GiB plus512 MiB, available RAM >=512 MiB. Current scratch is
zero and available disk is approximately13.57 billion bytes; measure again
before the guarded command. No extra environment/cache is needed.

Run the affected pure roster with the existing serial Stage3 owner. Record
analysis under a fresh `stage3-native/readback-dust-design-01` and preserve all
failures; all native ledgers must remain five unchanged intents. The only
deletable path is the previously registered ignored inactive
`.maturin/q121-16-4/attempt-001/scratch/stage3-native-pytest`.
The exact-wheel extraction must remain absent. Host PID/cwd/FD/maps and
source/data/artifact/evidence hashes are required before cleanup. No other
cache, source, artifact, receipt, packet or environment is deletable.

Exit: mathematical/source diagnosis and reviewable design are complete, or a
concrete unresolved condition is reported. The shared behavior failure and
three unrun pilots remain open regardless of a passing pure test suite.
