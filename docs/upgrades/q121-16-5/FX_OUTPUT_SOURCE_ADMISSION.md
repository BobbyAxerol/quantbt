# FX/Output Source Successor Admission

Owner approves source implementation and pure tests after cold design on
`f357512`. This is not permission for Cargo tests/build, native import/staging,
account execution, retained payload/checkpoint decode, network or Q121-16.6.
The existing design, receipts and six HELD descriptors remain immutable.

## Scope

- Add explicit `financial_fx_invalidation_v1` capability and native source
  observation/tombstone, with source tests written but not run in Rust.
- Correct cold posting continuity and independently reconcile principal/fees.
- Add full-output certificate structures and fail-closed completeness guards.
  Unknown emitter/error/cardinality proof remains HOLD_OUTPUT_BOUND.
- Run only synthetic pure tests, blocking native/financial entry points.

## Execution Budget And Custody

One pure worker and one numeric thread, at most 180 seconds per command and
600 seconds cumulative pure qualification including failures, RSS <=2 GiB.
New source/custody evidence <=8 MiB; total phase nonraw <=96 MiB. Disk reserve
>=5 GiB+512 MiB, RAM available >=512 MiB, at least 10,000 free inodes.
Initial disk free 12,479,225,856 B; free inodes 6,204,211.
This separate approved source-test grant does not reset old normalized read
time 556.990146440/600 s or decompression debit 1,806,944,841 B. Zero new read
intent; no opening any retained encoded source/checkpoint/account payload.

Before edits, tracked carry/native-reader and selected Python/oracle sources
are preserved under `.maturin/q121-16-5/attempt-001/fx-output-source-01/predecessor`.
Verify their hashes against HEAD before qualification; document approved
deltas rather than pretending old source pins still certify new source.

Disposable inventory: only
`.maturin/q121-16-5/attempt-001/scratch/fx-output-source-01` (synthetic pytest
files/cache only, <=64 MiB). Preserve predecessor source, logs/JUnit, failures,
all real data/checkpoints/artifacts and active environments. No broad cleanup.
Exit requires no owned worker, host ownership check before removing this
registered scratch, source/evidence custody and explicit scope limitations.

Native tests/build/exact-wheel qualification and bounded derived-checkpoint
counts each require later admission; no automatic account retry or phase exit.
