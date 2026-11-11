# Q121-16.5 Limited Pilot Preparation Custody

**METADATA_ONLY / NO_DELETION / EXECUTION_NOT_AUTHORIZED.**
11 November 2026, UTC. [Admission proposal](../upgrades/q121-16-5/LIMITED_PILOT_ADMISSION.md)
and [preparation receipt](../upgrades/q121-16-5/limited_pilot_preparation_receipt.json)
bind current scope, not native execution or whole-phase PASS.

## Inventory

- New preparation lane:
  `.maturin/q121-16-5/attempt-001/limited-pilot-preparation-01`.
  It contains metadata only, including historical README bytes and the retained
  first source-span validation failure. No financial packet was produced.
- Current scratch inventory is empty. No consumer, environment, native staging,
  cache, service, mount, raw archive or evidence file was removed or replaced.
- Proposed future `limited-pilot-01` retained lane and its three scratch roots
  (`prepare`, `native-stage`, `run`) remain absent. Their prospective256 MiB
  ceiling and later host PID/FD/maps cleanup are not activated by this receipt.
- No host process ownership/deletion check is claimed: there was no deletion.
  Available disk changes from unrelated activity are not claimed as reclaimed
  bytes. Native calls, tests, decompression, restore/build and HTTP are zero.

## Retention And Resources

Current new metadata cap2 MiB; one serial reader/RSS512 MiB; zero scratch and
recorded validation/closeout<=600 seconds. Preserve raw and every scientific,
failed/passing receipt, source/artifact pin, exact wheel and active environment.

At metadata validation:12,580,151,296 free bytes;6,204,603 free inodes;
6,831,824,896 available RAM bytes. These exceed current5 GiB+2 MiB reserve,
10,000inodes and512 MiB RAM requirements; they are not future launch guarantees.
Measured nonraw phase footprint was11,509,760 bytes before final metadata.
Adding proposed64 MiB pilot plus2 MiB metadata headroom forecasts80,715,776
bytes, below proposed96 MiB. Raw192,098,712 payload bytes remain separate and
protected; future raw+scratch must still fit512 MiB.

Source/artifact readback uses streaming hashes, not wheel extraction or native
import. All303 current Rust members match the existing build input pins and
the retained wheel hash matches its existing output seal. That is artifact
custody, not fresh installed/runtime qualification. A closed read-only reviewer
checked native sequence/clock/consumption contracts without running them.

Old README pointer content is retained with its original digest; current summary
pointers may advance, but runtime/tests/raw inputs have no exemption. The owner
plan hunk remains outside the task's commit. Final receipt checks current new
metadata size and all protected input hashes; no blanket cache/data cleanup,
financial retry, phase16.6, CI, push or publication.
