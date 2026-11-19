# Shared Public Event Score Contract Admission

19 November 2026 UTC; baseline `ff4dd20`, approved P0/P3 integration under
[the execution plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Integration And Invariants

Native MET V2 is not a drop-in replacement for the public event scalar-score
contract. Preserve both: do not change objective samples, annualization,
DDOF, ratios, trade/activity conventions or legacy defaults by renaming fields.
Move/re-export the existing std-only Rust reactive scalar reducer into the
engine's shared metric layer, without duplicating its accounting or formulas.
The existing reactive FFI remains a compatibility import of that same owner.

Add a versioned explicit public-event score policy to the chronological Rust
request/result. Its identity includes trading_days and prepared median-delta
annualization; public elapsed duration uses the declared pandas-microsecond
convention. Existing native reactive elapsed-nanosecond behavior remains its
default. Account observations are borrowed from the original FullSession pass;
no retained-path replay, new financial engine or missing-metric zero fill.
No-policy request/default/native MET V2 identities remain frozen. Legacy bar
side/count fields remain labeled legacy, not closed-trade/campaign outcomes.

Review the metric-contract zero-base setter/fingerprint gap with source
controls; an explicitly selected policy must not be silently reset or omitted
from identity. Preserve default-policy fingerprints through a tagged optional
extension where applicable, not by rewriting existing hashes.

The public/prepared/WFO follow-through remains mandatory: existing public
metric/result adapters and window clocks must consume the explicit contract;
unsupported whole-tape/runtime combinations cannot bypass guards. In particular,
the legacy callback loop currently ignores non-full score window bounds, so
that route must not be certified or used as a WFO substitute without fixing
its execution boundary. This source stage is not whole-public/WFO acceptance.

## Source Stage Tests And Budget

Expected-value tests cover daily/bar fallback, first/zero-base observations,
negative/no-downside ratios, finite/undefined values, custom annualization,
submicrosecond/multiday/negative-epoch clocks, liquidation tails, activity and
side conventions, and actual reducer work receipts. Request tests cover
policy identity, no-policy compatibility, owner/window/reset independence,
score/audit economics and existing chronological financial counterexamples.
Full affected Rust library rosters, formatting and architecture are required;
pure Python controls may specify math/ingress but do not execute accounts.

Source/library stage: two hours from initialization, 1,800 guarded
commandseconds, at most900/command; one worker/thread, source RSS512MiB or
Rust compile/test2GiB, RAM available512MiB. Scratch3GiB, retained96MiB plus
8MiB publication, disk reserve5GiB plus whole3,176MiB remaining forecast and
10,000 free inodes. Zero wheel producers, Python/native financial calls,
optimizer/study reruns, network, CI/push/release. Rust library tests do execute
synthetic transitions. Exact lane:
`.maturin/q121-16-7/attempt-001/public-event-score-shared-01/`; cleanup only its
inactive scratch after host PID/FD/maps and two protected-hash passes. Preserve
all source/preimages/binaries/logs/FAILs/costs. FFI/runtime/installed qualification
follows source gates, with a separate registered bounded admission; no old
receipt or the full P0/P1--3/16.7/16.8 gate is promoted by these units.
