# Actual Parquet Codec Qualification Admission

21 November 2026. Baseline `2b2f5f9`, existing P0/P3/16.7completion before final
16.8artifact qualification. [Authority](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide41](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-41),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).
The source-lineage repair and exact scratch custody are committed. No account,
optimizer, Rust build, CI, release or default change in this lane.

## Fixed Dependency And Source Rights

Read-only inventory found no reusable local PyArrow/fastparquet installation or
wheel. Use the one CPython3.12/Linuxx86_64wheel already locked in `uv.lock`:
`pyarrow==25.0.0`, `manylinux_2_28_x86_64`,50,088,993bytes,
SHA256`5d1dbf24e151042f2fa3c129563f65d66674128868496fb008c4272b16bdf778`.
Host CPython3.12.13/glibc2.35matches that tag. This is not a latest-version search
or a new QuantBT package dependency. Keep `uv.lock` and main environment unchanged.

After pure admission gates, allow exactly one HTTPS GET to its locked
`files.pythonhosted.org` URL: no credentials/query/redirects,64MiBceiling,
180second external guard, durable debit before HTTP. Exact declared size/hash
must match before import/extraction. Preserve partial/failed downloads; no
automatic retry or alternative wheel. No other network requests/data collection.

Verify all RECORD hashes/sizes, names, regular members, Python/platform tags,
metadata and active requirements before staging. Reuse the existing generic
RECORD validator with lazy member reads; no global archive-cap increase.
Extract all members to one isolated scratch target only after admission, with
<=384MiBuncompressed and<=10,000members; no scripts, `.pth` or `.data` fallback.
Verify exact loaded module origin/version and staged-file hashes; no pip/UV or
main-site modification. Retain the original exact wheel for final offline reuse.

## Actual Evidence

Use real PyArrow with one CPU/IO thread. Test actual Parquet roundtrip of
canonical non-null/null lineage, repeated partial IDs, nested exact integers,
empty tables and UTC nanosecond timestamps; keep unsupported dtype errors.
Re-render the same eight saved successful public results to24new Parquet files
through the actual production writer; compare every field/row/order and passive
financial-state hashes. JSONL/pickle/native originals remain unchanged. These
are codec/source-producer proofs, not new public account returns, installed-core
qualification, financial replay or an alpha-economic study.

## Budget, Failure And Cleanup

New grant hard stop21November18:30UTC;2,400failure-inclusive commandseconds,
controller<=1,800including the one HTTP command,120metadata/360hostcustody.
One worker/thread; pureRSS512MiB, compiled-codec/stagingRSS2GiB; each command
<=180seconds. Scratch<=512MiB, retained<=96MiBplus16publication, wholepeak624MiB,
diskreserve>=5GiBplusforecast,RAMavailable>=512MiB/inodes>=10,000. Original
serialized-public cap2MiBunchanged; no truncation, dropped audit or fake success.
On a new failure retain all facts and stop before unused work; narrow in-scope
recovery must be documented, never replaying accounts or blindly downloading.

Before edits retain genuine current images; pin dependency, producer, harness,
test and reused-account inputs. Host PID/FD/maps twice, two inherited hash
passes, archive/readback exact inactive scratch and local commit at exit.
Keep source/data/alphas/artifacts/FAILs/env/offline dependencies. No broad cache
deletion. P2/async-action/performance and final16.8remain mandatory; noCI/release.
