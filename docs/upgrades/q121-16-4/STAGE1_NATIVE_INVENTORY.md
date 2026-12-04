# Stage 1 Native Preparation And Pilot Inventory

Status: OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS. Read the
[machine admission](stage1_native_admission.json), [fixed recipe](STAGE1_NATIVE_PILOT_PROPOSAL.md)
and [phase](../../../upgrade/implement.md#q121-16-4). No execution is claimed here.

One worker/thread; <=120 seconds per financial run, <=1,200 seconds aggregate
including tests/preparation/restore/readback/failures, <=8 fresh native sessions.
RSS <=2 GiB, available RAM >=512 MiB, free disk >=5 GiB +512 MiB and 10,000
inodes. Scratch <=64 MiB, entire-phase retained <=128 MiB (target96), incremental
retained forecast64 MiB, not a guaranteed compression ratio. Admission and every
command recheck resources; failed finance stops, no automatic retry/cap reset.

Exact disposable roots, registered before tests/restoration:

- `.maturin/q121-16-4/attempt-001/scratch/stage1-native-pytest`
- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`

The first holds only reproducible pytest/config/cache files; the second only
exact verified native wheel members. No environment is created or modified.
Preserve source/Git/unrelated owner edit, private data/alpha, all raw archives,
old/new exact artifacts, prior 16/4/9 financial intents, all current/historical
passing/failing receipts and full numeric packets. Pure source gate/request
hashes are rechecked; newer operational source is separately frozen.

Cold packet/oracle qualification and structural/source/output admission precede
exact-wheel restoration and all pilots. Finance is persisted before rendering;
lossless complete numeric outputs are retained with create-only intents.
The source-reviewed conditional numeric-history bound is40,921,136 bytes across
eight runs; order/package/header/log bytes and actual complete-clock fit remain
separate. Never truncate observations or split the shared account to fit a cap.

After all owners exit (including failures), verify host PID/FD/maps/cwd and
protected hashes, remove only these inactive ignored roots, then recheck hashes,
artifact/data custody, intents, disk/inodes and actual recovery. No broad cache,
environment/service/data removal, build, HTTP, optimizer, CI or release.
