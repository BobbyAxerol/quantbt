# Signal WFO - Bounded Custody Reader Successor

17 November 2026 UTC. The telemetry successor retained its FAIL and measured
575,373,312B peak RSS,9,814,016B retained and5,772,009,472B free. Only RSS failed
the unchanged512MiB cap. Do not certify the earlier unmeasured resource failure
or the source cleanup's unmeasured process peak retrospectively.

The current reader recursively retains decoded history. The actual chain has
83layers/14,483,159serialized bytes; this is not a new financial workload.
Add a focused tools-only iterative reader: first authenticate each layer and
retain only path/hash, then replay oldest-to-newest with a second hash check.
Do not retain all decoded generations. Preserve exact add/remove/old-hash
replacement semantics; detect cycles and changed layers. Test differential
fixtures at0/1/83/160layers, changed parents, changed replay data and invalid
removal/replacement before applying it to the real chain.

One fresh cold publication successor replaces only the reader import and adds
the already-approved pre-assertion measurements to the pinned original operator.
Prove the remaining AST identical. Preserve both prior publication scripts,
deltas, FAILs and all costs. No source/account/evidence deletion or financial
rerun. Same600source-command seconds/02:00UTC18November/512MiB RSS/48MiB retained/
32MiB scratch/5GiB reserve plus forecast; prospective pure command<=60seconds
and cold publication<=120seconds. Keep measurements at import, reader, host and
final stages. If a guard still fails, retain it rather than raising the cap.
No native/JIT/compile/build/optimizer/network/CI/release.

The first helper-test command retains its setup FAIL (0.760390511seconds):
previous cleanup had removed scratch, and the new guard did not recreate its
parent before pytest. Zero test nodes ran. The publication preflight then
correctly refused execution. Narrow successor: recreate only the registered
scratch/tmp parent at seal, verify rather than rebook the two earlier failure
debits, seal fresh custody-registration-2 and run nine untouched helper tests.
No helper/production/gate change; all prior debit remains cumulative.
