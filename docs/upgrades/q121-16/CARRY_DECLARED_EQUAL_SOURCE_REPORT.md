# Carry Declared Equality Source Report

## Scope And Admission

2026-11-16 UTC, optional disjoint F4 source work under
`CARRY_INPUT_REF_RECOVERY_ADMISSION.md` and
`COMPLETION_EXECUTION_CONTRACT.md`. Worktree supplied by owner:
`upgrade/local/q121-16-7-owner-followup`, supplied HEAD `2ffa9e8`
(not independently read using Git). Only the new comparator, its new focused
test and this report are writable. No existing helper/codec changes. Main owns
F1/F2, actual two-pilot equivalence, source seal and any commit.

Prospective test lane: authored in-memory trees only; one numeric thread,
RSS <=512 MiB, <=180 seconds per command, <=120 source commands, hard stop
2026-11-17 00:24 UTC. Retained new source/report allowance 128 KiB, scratch 0.
No fixtures, bytecode, pytest cache, environment creation, JUnit or file logs;
stdout/stderr remain in the tool transcript. Cleanup inventory is empty;
no deletion is authorized or planned. Before tests: free 8,974,331,904 bytes,
5,934,958 inodes; MemAvailable 6,699,348 KiB. No broad artifact/process audit
is claimed, and no original protected data is read for this side task.

## Contract

`assert_declared_equal(actual, expected, *, max_bytes=None)` returns None or
raises ValueError with a tree path. Neither tree is decoded or reconstructed.
Only NumPy is imported by the module; no codec, QuantBT or class-name import.
Both sides are checked, including when they are the same object.

Exact scalar types, complete dict keysets, tuple/list distinctions, all nested
fields, declaration marker schemas, and full array/scalar bytes are compared.
Array dtype.str, absent metadata, shape and C-order bytes are checked without
tolerance or a digest shortcut. Float hex preserves signed zero and infinities;
Python NaN sign/payload collapse matches the old encoder, while NumPy NaN
sign/payload bytes remain exact. Primitive dtype restrictions, empty string
scalar byte exceptions, max-depth/node and per-tree projected byte budgets
follow the old codec. Limits are 32 levels, 131,072 visits, default 64 MiB and
explicit maximum 192 MiB. This is not a JSON/base64 wire-size admission check.

Explicit narrower input boundary: already-cold exact dict/list/tuple/primitive
types and exact, C-contiguous bytes-backed sealed ndarrays, as returned by
declared/decode. Live dataclasses/enums/NumPy scalars/dtypes, general Mappings,
mutable arrays and arbitrary read-only owners must first pass the unchanged
codec. This intentionally does not replace declared() on its wider input set.
Only the five named dataclass declarations and FinancialWfoStatus enum are
admitted; all names are fully qualified constants. Dataclass field sets are
not independently interpreted as live class schemas: both complete sets must
match, and every identifier-named field is compared. Header/generic mappings
remain open to exact string keys, reserving TAG. Marker extra fields,
unregistered declarations and wrong declaration kinds fail closed. Matching
cold records do not certify semantic field validity or financial truth.

## Verification Status

Initial test launch FAILED before collection: pytest's default logging plugin
opened `/dev/null` for writing; the source-only audit hook denied it. No test
ran and no file was written. Transcript chunk `8df5fd` retains the traceback.
Debits: measured pytest interval 0.057768898 s, outer wall 0.29 s,
peak RSS 28,487,680 bytes, filesystem outputs 0, exit 99 (pytest internal 3).
Narrow successor: disable only pytest's logging plugin (`-p no:logging`),
preserving the exact no-write/data-read/execution guards, resource limits,
source inputs, and empty cleanup inventory. No codec change or data admission.

Second launch FAILED in fixture setup: the exact import allowlist omitted
`quantbt.core.research_audit_artifact`, which research_audit imports at module
completion. All 134 nodes reported that one cached fixture failure; no test
body or forbidden financial/native module executed. Transcript chunks
`ded3df`/`0dd02a`/`266989` preserve the failure. Debits: 9.649241449 s measured
pytest interval, 9.98 s outer wall, RSS 89,882,624 bytes, filesystem outputs 0,
blocked runtime I/O 0, exit 1. Narrow successor adds only that exact pure-source
dependency to the test allowlist, retaining every other denial; subsequent
commands use `-x --tb=short` to stop at the first failure. No codec changes.

Third launch: 131 PASS, one test FAIL, stop at first failure. The authored
budget test compared live NumPy input projection against cold-record validation;
the latter also checks reserved marker mapping-key bytes, exactly as
`declared(cold)` does. Transcript `363733`/`b58e9d`; 1.579152631 s pytest,
1.89 s outer wall, RSS 86,503,424 bytes, filesystem outputs 0, blocked I/O 0.
Narrow successor corrects only that oracle test to apply the old codec to the
same already-cold input and include its mapping-key floor. No comparator/codec
changes. In particular budgets mean declared(cold), not declared(live).

Fourth launch: 132 PASS, one node-budget test FAIL, stop at first failure.
Same test-oracle boundary issue for live NumPy values under tiny monkeypatched
node limits; cold marker dictionaries have additional mapping cardinality
checks. Transcript `f2427f`/`fc398f`; 1.662834647 s pytest, 2.01 s outer wall,
RSS 86,523,904 bytes, filesystem outputs 0, blocked I/O 0. Narrow successor
projects the authored samples before lowering limits, then compares old
declared(cold) acceptance with comparator acceptance. No helper/codec changes.

Fifth launch PASS: all 134 tests, 1.52 s pytest summary/1.618160659 s measured
interval/1.91 s outer wall, RSS 86,024,192 bytes per outer time (85,159,936 per
in-process sampling), filesystem outputs 0, denied runtime I/O 0. Transcript
`0b8c98`/`423add`. The four preceding failed launches remain failures above.

Final prospective source check: consolidate dtype exception wrapping and ensure
Python's integer-to-string digit-limit ValueError also carries the tree path;
one authored test forces that limit temporarily and restores it. Rerun only
the focused file under unchanged guards/caps, with the same empty scratch list.

Final result PASS: **135 tests in 1.43 s**, measured interval 1.521454388 s,
outer wall 1.93 s, outer peak RSS 85,807,104 bytes (84,832,256 in-process),
exit 0, denied I/O 0, filesystem outputs 0. Transcript `7af60a`/`d9d4fc`.
The source-only process applied a 512 MiB RLIMIT_AS, 120-second timeout, numeric
thread environment values of 1, disabled bytecode/plugin autoload, and an audit
hook denying writes, protected data paths, sockets and subprocess execution.
Fixture import guards precede codec imports; the only admitted QuantBT source
imports are the isolated core namespace and the two research_audit modules.
No registered result class is imported or constructed.

Focused invocation inside that guarded process:

```text
pytest -q -x -s --tb=short -p no:cacheprovider -p no:logging
  --confcutdir=tests/q12116 --rootdir=.
  tests/q12116/test_carry167_declared_equal.py
```

Coverage includes every authored field of all five named dataclasses, the enum
value, generic nested header/binding mappings, missing/extra keys, exact scalar
types, tuple/list differences, nonfinite floats, signed zero, every byte offset
of each nonempty array fixture and NumPy scalar payload, dtype/shape/endianness,
datetime units, empty arrays, reserved marker schemas, unknown names, sealed
ownership, depth/cycles, per-cold-tree byte/node limits and error paths. The
same/different oracle compares complete old-codec encodings in both directions;
the comparator has no encode/hash shortcut. This is authored conformance, not
independent validation of real financial contents.

## Source And Cleanup Receipt

Closed 2026-11-16 23:04 UTC, before the 00:24 UTC hard stop; main may now seal
these sources. Final source identities (SHA256, logical file bytes):

| New worktree source | Bytes | SHA256 |
| --- | ---: | --- |
| tools/q121_runtime/carry167_declared_equal.py | 9698 | 939c08214d0643491480570351b43888a3a1143edc151d4b40706f8265c2c6c9 |
| tests/q12116/test_carry167_declared_equal.py | 19329 | 42bf04e6473b4e656aef8b77d696585645b3be2f113022b761f1d2ab6bb14ac0 |

All three pre-test protected source hashes above rechecked unchanged. Only
these two new source files and this report were written by this delegate.
No Git/source-state audit of main's concurrent edits is claimed.

Cost ledger at final verification: 41 shell launches (six test attempts),
nine apply_patch operations and six session polls; under 120 aggregate source
operations including clock/discovery calls. All six test outer walls total
18.01 s, measured pytest intervals total 16.088612672 s. Conservative total
command debit 70 s includes one second each for the 35 non-test shell launches,
nine patches and four metadata calls, with test polling already covered by
outer test walls. Peak observed RSS across attempts 89,882,624 bytes, below
512 MiB. No timing/performance improvement is inferred from these test costs.

Cleanup: exact disposable inventory remains empty; 0 files/links deleted,
0 bytes reclaimed, no fixture/cache/bytecode writes by the guarded tests.
Final pre-report-close filesystem sample: 8,962,289,664 bytes free,
5,934,929 inodes, observed free delta -12,042,240 bytes from the admission
sample. Shared filesystem changes are not attributed to this delegate.
New retained source bytes total 29,027 plus this report (<16 KiB), below the
128 KiB local allowance. No environments, artifacts, logs or data were removed.
This is a source-local empty-scratch receipt, not the parent's full protected
pin/host-PID/FD/maps/native resource audit.

**Integration remains HELD:** main must compare the two already-saved pilot
sidecars using the complete old-codec oracle before any later bulk use. This
delegate did not read them, change the measurement helper, or authorize bulk.
The unchanged codec is the equality oracle for supported cold trees. Tests
must install import denials and isolated QuantBT/core namespaces before the
codec imports research_audit. No fake live result is constructed.

Pre-test protected source SHA256:

| Source | SHA256 |
| --- | --- |
| carry167_score_supplement.py | f7cdf586228f9eb276aafed0ef5355473d8bad70ad2b3ed8ecf2e75a7d37618e |
| campaign164_store.py | 9d3c33b4e22339d90fb4d4a3ccdd01c53cdfa9e733c236921c6c4d1188712489 |
| src/quantbt/core/research_audit.py | b7347591cdc7b71b0def67a3417847c56dc33dabf311f6640a8a50633f13c70e |

No original packet/data/blob/inventory/census/actual-sidecar reads, financial,
backend/native/JIT/model/optimizer execution, network, build or Git commands.
No speedup, full resource/native audit, live-result qualification, actual
two-pilot equivalence or F1/F2 completion is claimed by this report.
