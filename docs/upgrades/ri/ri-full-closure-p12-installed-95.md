# RI-12 — Installed qualification on the Q121 /95 depth epoch

The exact composed candidate `3e0fec2dd27f8e11101790f3f4c3f7679b8b7e7a`
combines Q121 `1f159c5` with RI `a029beb`. Its Git tree is
`3a72aafe9e0ed950a358bb53393653097ad815bf`. The direct offline core
wheel and the wheel rebuilt from the retained sdist are byte-identical
with SHA-256 `15d11353de967a32ea8f8e58622937f633d4ba0e722efd867f75537a25014519`.
Of 821 core package members, only the financial replay boundary and APF
bootstrap inference changed from the /94 catalog candidate. Q121 owns
the native depth epoch, ingress and restore contract. RI owns APF and
the composed consumer checks.
[Machine receipt](ri-full-closure-p12-installed-95.json) ·
[Q121 /95 handoff](ri-full-closure-p01-handoff-95.md)

| Consumer | RI regressions | Q121 depth regressions | Optional Parquet export |
| --- | ---: | ---: | ---: |
| Synchronized source | 230 passed | 20 passed | 1 passed |
| Direct wheel | 230 passed | 20 passed | 1 passed |
| Wheel rebuilt from sdist | 230 passed | 20 passed | 1 passed |

The RI roster includes all 209 preceding /94 cases. Each consumer
loaded the exact Q121 /95 ELF and agreed on direct and streamed depth
admission, quote FOK units and five retained predecessor checkpoints.
Two checkpoints restored and three stale or invalid prefixes were
refused. Both installed consumers also refused the old /94 native
capability on the direct and streamed /95 routes. APF retained exactly
67,108,800 bytes for 8,388,600 indices, produced the same indices and
public report in all three consumers, and exercised the typed budget
refusal. The optional Parquet case passed using the retained PyArrow
25.0.0 wheel after verification of its 753 file members.

Q121 /96 `45817ef` retains the same producer artifacts and adds
qualification without changing packaged code. The three owner ledger
receipts agree on five fills, nine lots, ending free balances of
19,085 quote and nine base, one reset and one gap. The /96 proof is a
readback of the retained owner execution. The RI consumer above is
the isolated /95 composition.

The first admission resolved mutable owner documentation against the
committed handoff. A source disk preflight stopped before execution,
and two source command attempts stopped before a clean runner exit.
The first Parquet admission stopped before extraction on the distinction
between ZIP directories and RECORD file rows. All these stops and the
corresponding successful receipts are preserved.

Twelve host-checked retirements observed **388,431,872 bytes
(370.44 MiB)** of cumulative free-space increase across their separate
intervals. This includes **159,014,912 bytes (151.65 MiB)** at the
final PyArrow and cache retirement. These are successive scratch
retirements after new staging. At final cleanup the filesystem had
5,645,049,856 available bytes and 5,641,627 free inodes. The candidate
pack, exact packages, logs and results remain hashed, and the final
retirement verified 198 pins. Scratch is empty. A future run requires
fresh staging from the retained artifacts.

Phase 12 steps 56–58 gain scoped local evidence. The coverage matrix
validates 216 requirements, 96 receipts and 464 assertions. Current
full public WFO and reactive workloads, original owner data and final
tuple gates `INT-02` and `V11-01` remain open. All 29 final signoffs
remain open. Independent confirmation has zero looks. Fresh replay or
optimization, holdout access, CI, merge and publication need their
own approvals. RI-12 owns installed follow-up and Q121/WFO and the
named custodians own the missing producer originals.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12-installed-95)
