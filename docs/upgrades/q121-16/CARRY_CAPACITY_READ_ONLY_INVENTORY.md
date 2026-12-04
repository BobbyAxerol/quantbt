# Carry Queue Capacity - Read-Only Follow-Up

16November2026UTC, after commit21004dc. This is operational discovery under
[16.7](../../../upgrade/implement.md#q121-16-7), the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and detailed guide
[sections31/42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md).
**No deletion, financial call, native build, network download or runtime grant.**
The [current114receipt](CARRY_OUTPUT_PREPARATION_REQUALIFICATION_REPORT.md) is
qualified. Its cleanup free12168966144B was179064832B below the engineering
6GiBretained/512MiBscratch/5GiBreserve scenario, before later report growth.
Remeasure at admission; do not treat these estimates as safe reclamation.

## Repository And Cache Discovery

Read-only `du` reported the following KiB. Directory allocations are not proved
last-link savings, nor proof that every member is disposable.

| Candidate | KiB |
|---|---:|
|rust/target/debug/build |129880 |
|rust/target/release/build |11980 |
|rust/target/debug/.fingerprint |8760 |
|rust/target/release/.fingerprint |1800 |
|.pytest_cache |616 |
|tools/tests/src pyc/pyo combined |22196 |
|/root/.cache/pip |48540 |

The pyc census used `rg --files --hidden --no-ignore` limited to tools/tests/src,
then `du --files0-from` (no private alpha/data traversal). The pip cache remains
unreviewed: verify offline dependency/artifact references before any removal.
`/root/.cache/uv` is absent; this does not imply the actual offline UV dependency
cache is absent or disposable. Keep the real active cache/environment.

Debug root also retains a roughly35MiB `lib_quantbt_native.so` dated04September;
no removal is authorized by this observation. Check historical artifact/pin/
consumer references and host mappings first. qms04/qms08candidate roots,
release/raw libraries, wheels and exact qualified artifacts likewise stay kept.
Do not manufacture an adequate forecast by counting an unreviewed binary.

## Local Docker Discovery

One host read,0.593716607tool-reported command seconds, exit0, bounded15s:

```sh
timeout 15s env -u DOCKER_HOST -u DOCKER_CONTEXT docker --host unix:///var/run/docker.sock system df --format '{{json .}}'
```

| Type | Total | Active | Size | Reported Reclaimable |
|---|---:|---:|---|---|
|Images |4 |4 |4.086GB |4.086GB (100%) |
|Containers |6 |6 |37.72MB |0B (0%) |
|Local Volumes |3 |1 |164.4MB |164.4MB (99%) |
|Build Cache |0 |0 |0B |0B |

These are CLI aggregates, not an independently verified per-image/reference/
allocation inventory. Active counts contradict a naive interpretation of the
image reclaimable percentage; **do not prune images from this table**. No
container/service was stopped and no image/container/volume/cache was deleted.
Volumes are not candidates just because the CLI labels them reclaimable.
Local socket was explicit; no remote Docker context, pull or credentials used.

## Next Safe Action

Prepare exact reproducible scratch/cache/unused-consumer membership and protected
reference/host-owner checks. Preserve current interpreter, required offline
dependencies, every scientific source/data/FAIL/receipt and exact artifacts.
Only then register a finite cleanup manifest, actual last-link forecast and
host execution; remeasure real free bytes/inodes afterward. No blanket target,
cache, .maturin, environment or Docker-volume deletion. Current fullqueue source/
field/type/output/time/resource admission remains separate and NOT_ADMITTED.
All remaining route producers/Mode1matched/soak/16.8requirements remain intact.
