# Shared Preparation Key Integrity Admission

19 November 2026 UTC; baseline `bb815eb`. Approved P0 correctness follow-up
under [the execution plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3)
and [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
This is not a new research phase, optimizer run or financial default change.

## Defect And Scope

The shared private preparation digest concatenates scalar JSON without framing.
Pairs such as `(1.0,23.0)` / `(1.02,3.0)` can therefore alias a legacy account
template. Atomic-package integer groups can also alias command time/identity.
First retain a bounded cold reproducer on the unmodified source. Then use an
explicit versioned, length-delimited key encoding across existing callers.
Keep the preparation container schema, all native fingerprints, financial
contracts, input units, method/RNG/defaults and account authority unchanged.
Expose the key format in cold cache diagnostics. Old cache signatures are
historical; reconstruct preparation instead of treating old Python keys as
current keys or altering prior receipts.
Python market signatures and the aggregate scenario-batch request signature
also change with the key format. They are not all Rust fingerprints; native
per-request/template/policy fingerprints remain a distinct identity. Existing
public metadata containing Python signatures must be interpreted with its
source/key version, not compared as cross-version financial identities.

## Verification

Pure tests cover scalar boundaries, namespace/part boundaries, array dtype,
shape/content/order and empty/noncontiguous inputs, repeatability and cache
reuse versus invalidation for legacy templates and atomic-package requests.
Run the affected preparation/consumer regression roster and architecture.
Reuse the exact prior native wheel only after those gates. Reconstruct the 20
prior chronological requests and check their native template/request/policy
identities without executing them. At most two new flat-account controls on
the formerly colliding legacy economics prove actual final capital 1.0 versus
1.02. Complete inputs/outputs are saved before assertions. No previous account,
optimizer, financial research, Rust build, dependency installation or network.

## Resources And Exit

90 minutes from initialization; at most 1,200 guarded commandseconds and 300
per command; one worker/numeric thread, source RSS512MiB/native2GiB, available
RAM512MiB. Scratch256MiB, retained64MiB plus8MiB publication, disk reserve5GiB
plus the whole328MiB remaining forecast and10,000 inodes. The exact lane is
`.maturin/q121-16-7/attempt-001/preparation-key-integrity-01/`; only its inactive
`scratch` is cleanup-eligible. Latest prepared-consumer final custody is the
parent. Preserve baseline source, reproducer, all FAILs/logs/full packets and
costs. Two protected-hash passes and host PID/FD/maps checks precede cleanup.
No financial retry, CI/push/release or claim of whole P0/P1--3/16.7/16.8 closure.
