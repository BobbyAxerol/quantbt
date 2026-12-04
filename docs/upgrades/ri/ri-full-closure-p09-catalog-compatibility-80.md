# RI Phase 9 retained catalog compatibility on Q121 /80

The read-only audit checked **74 exact RI JSON files**. The corpus
includes 66 unique receipts behind the 76 coverage entries, six
installed example files and two newer local reports. All 74 parsed
under an independent duplicate-key and finite-number check. The
audited file hashes match their admitted identities.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-catalog-compatibility-80.json)

The audit found 24 distinct catalog references. Each uses the empty
root pointer. The target payloads are outside this metadata intake.
The result qualifies spelling for these 24 references. It leaves
resolution and array-token compatibility in original archives open.

Literal controls accept canonical array indices and preserve numeric
dictionary keys such as `01` and `-1`. They refuse the same spellings
when those tokens index an array. Separately, the controls refuse a
duplicate key and a numeric overflow during decode. The production
policy still needs an owner decision under the unified plan.

The first preflight tried to apply the per-JSON limit to the unified
plan. The verified run binds the exact plan patch separately and
keeps the same JSON cap. It read 2,124,675 bytes, created no scratch
and ran no build, financial execution, optimizer or holdout access.
The initial failure and successful audit receipts are retained.
