# Q121-16.5 One-Day Acquisition And Decode Admission

Owner approved after `460a42b`: one day only, no native pilot or16.6.
The [source proposal](L2_SOURCE_ADMISSION_REPORT.md) fixes Nov4 book400 and
Nov4/5 trade archives. The two scored source cells remain Nov4 00:00 and12:00
UTC, each half-open180seconds. No new date, source or favorable window selection.

## Frozen Budgets And Gates

- Three exact GETs from the previously observed catalog; <=192MiB/body,
  <=224MiB cumulative response payload, <=600seconds acquisition total.
  Reserve each attempt before DNS, no retry/redirect/credentials/HEAD/API.
  Unknown framing streams under the same cap; incomplete is not complete.
- One serial worker/thread, owned RSS<=512MiB. Source+temporary bytes combined
  <=512MiB; decoded normalized evidence/docs/receipts<=32MiB. Free disk
  >=5GiB+512MiB, available RAM>=512MiB and free inodes>=10,000.
- Offline tests/inspection/decode <=600seconds cumulatively; all failed
  commands count. Total attempted decompressed bytes <=2GiB across inspection
  and full decode, not a per-command reset. <=128 archive members, <=1MiB/line,
  <=1MiB ZIP central directory; no extraction or archive code execution.
- Transport/archive guard tests and source seal precede download. Inspect
  real headers/records before freezing a supported decoder; reusing venue
  live semantics without checking archive contents is forbidden. New decoder
  source/test inputs must be sealed and pass pure gates before full decode.
- Missing bootstrap, sequence, units, known clock or source completeness is
  an explicit blocker, not a silently shifted interval or synthetic fill.
  Archive integrity/custody, parsed source coverage and native replay are
  separate states. There is no own-order/queue/impact/latency calibration target.

## Ownership And Cleanup Inventory

Exclusive evidence lane:
`.maturin/q121-16-5/attempt-001/one-day-source-01`.
Only disposable root:
`.maturin/q121-16-5/attempt-001/scratch/one-day-source-01`.
Downloaded bytes stay in the lane's protected `archives/`, including failed
partial bodies; they are source data, not disposable scratch. Count them in
the combined512MiB working/source ceiling, not as zero-cost external storage.
The32MiB cap applies separately to normalized facts and preparation evidence.
Raw disposal is NOT authorized by this grant and will be reported separately.

Preserve all raw/archive SHA256, HTTP/CRC/container receipts, failures, exact
normalized source facts, source seals and logs. Only reviewed ignored inactive
temporary fixtures/cache may be deleted after host PID/FD/maps and hash checks.
Do not remove environments/services, previous evidence, alphas or artifacts.

## Decoder And Output Contract

Read native decimal text, timestamps and source row/member offsets without
rounding prices or inventing latency. Reject unsafe archive paths/types,
encrypted/unsupported ZIP members and decompression bombs. Prefix inspection
alone never certifies CRC/trailer or the rest of a day. A budget stop preserves
the exact attempted-byte counts and partial disposition, not a usable full pack.

Validate bootstrap at/before activation, update versus snapshot representation,
sequence/gap/reset, actual cadence/depth and trade timestamp buckets. No global
join is inferred from filename dates or file order across independent streams.
Received/publication clocks stay null unless present; modeled live availability
requires a later declared profile. No QuantBT/native import, account, optimizer,
build, CI, push, release, financial default or16.6 activation in this grant.
