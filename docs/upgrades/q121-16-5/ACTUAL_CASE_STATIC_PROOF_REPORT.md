# Actual Case Static Output Proof

## Status And Baseline

Baseline44b83d8, core1.2.1/native0.4.4 unchanged. Approved source/pure work
PASS; native execution NOT_RUN. Q121-16.5 remains OPEN. Owner's unrelated plan
edit and all old failures/evidence are preserved.
[Registration](ACTUAL_CASE_CERTIFICATE_REGISTRATION.md),
[facts](actual_case_static_proof_result.json),
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md).

## Planned Versus Actual

Derive six case counts from authenticated saved inventories, not another source
decode. Add full artifact-specific getter layouts and fixed heterogeneous tuple
domains for existing schema getters. Preserve codec values, array dtypes,
readonly ownership, aliases and null components. No core/Rust/API/account change.

## Authority And Contracts

The existing native financial owner remains matching/posting/reservation
authority. These helpers do not match or infer fills. For B book events, X FX
events, C commands and per-arrival eligible depth Li: F<=sum(Li),
R<=C+sum(max(1,Li)), operations<=2C+F, postings<=4C+3F. Scheduler total
<=3B+X+8+3C+R. Same-clock bound<=3D+8+3C+R assumes admitted receive=available
and input microstep0; final typed-input checks are still required. Effective
carry/order caps are both100000/1024/64 for these builders.

Sources: engine carry/orders liquidity, scheduling, admission, reports,
depth_fills and resources; native order_request/mod.rs configuration and
limits.rs. Configure/configure-liquidity/definition contribute3 nodes, safely
bounded by8. FX audit trace has one row/event, but terminal FX validity replaces
the currency entry; it is not a second full history. Two balance rows include
the absent-zero base possibility. Retained depth includes tombstones.

## Tests And First Boundary

Fresh170 primary tests PASS, zero FAIL/SKIP. Closed codec, masks, schema
coverage, native-count arithmetic, source/account oracle and cash-only cases
run with native/account/network denied. Architecture PASS, zero violations.
Saved-schema references are not new accounts. The schema witness is hash
bound to previously saved exact-wheel output; no performance inference follows.

| Case | Scheduler upper | Arrays | Array bytes | Header upper bytes | Disposition |
|---|---:|---:|---:|---:|---|
| W0-BASE |39952|123|720688|266769|REJECT, header exceeds262144 |
| W0-COMPETE |39953|123|720309|272145|REJECT, header exceeds262144 |
| W0-GAP |191|123|139105|237861|Wire domain fits; input/artifact gates pending |
| W1-BASE |43016|123|801869|255001|Wire domain fits; input/artifact gates pending |
| W1-COMPETE |43016|123|801869|255001|Wire domain fits; input/artifact gates pending |
| W1-GAP |208|123|166243|237861|Wire domain fits; input/artifact gates pending |

The conservative header bound, not a measured large native packet, rejects two
cases. It includes256bytes for every root metadata string and generic optional
failure domains. Do not increase limits, truncate audit, or call this an account
failure. A fixed-request metadata refinement must be separately source-bound
and tested before replacing this declaration. These original rows stay intact.

## Economics And Performance

No accounts/fills/new source reads or alpha economics measured. Pure command
5.175699seconds, sampled owned RSS78135296bytes; static case calculation
1.624954seconds, RSS62881792bytes. Not a speedup benchmark. Full packet4MiB,
header256KiB and emergency reserve9175040bytes remain unchanged.

## Compatibility, Limits And Next Evidence

Legacy actual admission still HOLDs. New declared layouts alone are not trusted
certificates. Fixed tuples are additive to research codec only; every schema
arity and item domain is checked without casting or dropping fields. Unknown
errors/getters still fail closed. No blanket finite bound for arbitrary Python
exceptions or a full observed/calibrated-liquidity claim is made.

Next: tighten metadata from the pinned static request domain, authenticate the
descriptor and complete pre-mutation admission, then fresh-stage exact wheel
before using the already conditional pilot grant. No16.6/CI/push/release.

## Cleanup And Artifact Index

Host check157PIDs,0busy;1238source pins, old evidence/stat custody and10current
files reconciled. Only registered scratch removed552960allocated bytes;
observed free-space change+995328bytes, not a second saving. Scratch0;
combined source-proof5570560bytes/6MiB, phase nonraw51970048bytes/96MiB.
Use `python -B -m tools.q121_runtime.actual165_proof` with seal/pure/bounds/
cleanup only on a fresh registered lane; old create-only lane cannot be rerun.
Machine facts include command/result/cleanup hashes and original dispositions.
