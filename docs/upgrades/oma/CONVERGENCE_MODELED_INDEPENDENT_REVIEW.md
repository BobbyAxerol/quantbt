# Independent review of the OMA modeled scope

**Independent technical review passed for the evidence named below.** The
reviewer took no part in producing the A151–A157 runs or the A156 worker.
The review covers OMA's modeled B4 scope on integration commit
`6d3296f2802a2e605f7d027dc20abbad3205854a`, tree
`32f5c0b21de5ebb4fbb7236fac2a861f917140f6`. The seven tracked files
changed since the tested review checkout `736da76` are documentation or
receipts. Runtime, packaging, examples and contracts match A151 source
`06aa0eb23d85fda9578c0e6fdb418e108851fb10`. The Q121, OMA and RI handoff
heads remain `95d4679`, `26aaa56` and `3000958`. The review resolves
the independent technical review component for this evidence and closes
the corresponding SDK-01, SDK-14 and SDK-16 review items within that scope.
[OMA scope and original dispositions](oma-12-report.md#pre-ci-disposition-for-the-proposed-limited-modeled-scope) ·
[B4 scope decision](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b4--quyết-định-phạm-vi-theo-chỉ-thị-maintainer) ·
[Guide §§19.4–19.5](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist)

| Evidence | Independent readback and scope |
| --- | --- |
| A151 installed package and clock delta | Both wheels hash to `e9d0ac89a3b92bfbfd2b31252ef4bbf44f3ee46d0a7b5675202e996f9951c117`. Each of the 843 package members matches the manifest in each wheel. The A090 native wheel and its ELF `911e3f977c806bec8bc223e934325614cb50d6f6a18d0fb4e34725d63c24af9c` match the installed evidence. Each role has the same four V3 refusals and ten V4 raw rows. [A151 receipt](../q121-16/convergence-a150-a151-v3-retirement.json) |
| A152 modeled state and restore | Each installed role has the same 37 passing JUnit IDs, including eight OMA IDs. These cover fixed-fact valuation, late marks, atomic audit, default/sequential/sealed feedback and pending-publication restore. All 103 sealed fixture members per role were checked. [A152 receipt](../convergence-a152-retirement-delta.json) |
| A153 source and A157 reset | The OMA source, chronology owner and chronology public shards report 557, 20 and four passing IDs respectively. A157 reports two raw native V2 reset cases for Q121. These runs keep their source or raw-native identity. [A153 roster](../convergence-a153-v3-roster.json) · [A157 receipt](../convergence-a156-acc09-sdk15-installed.json) |
| A156 SDK-15 and A155 V11-01 boundary | Two OMA checks per A151 role agree on the Rust V4/OLHC fill at 108.5, fee 0.0434, closing equity 20,015.4566 and predecessor APF V1 archive readback. All eight synthetic archive files match the worker's manifest. Archive guards record zero execution calls, minute calls and pre-cutoff table reads. A155/A155B receipts retain nine RI IDs per role and their own checkpoint. Those receipts supply the V11-01 review boundary. [A156 receipt](../convergence-a156-acc09-sdk15-installed.json) · [A155/A155B receipt](../ri/convergence-a155-v11-01-installed-readback.json) |
| A149B and earlier rollback | A149B completed eight cold restores across both roles, with four identical case records per role, zero new roots and the first receipt at 120,000,000,020 ns. The first A134 attempt retains its failure. A149B keeps its `076a486` core pin. The `/112` and `/122` OMA rollback evidence retains nine matching cold restores and 18 active-target refusals on its named artifacts and packets. [A149B receipt](convergence-a149-a134-installed-reader.json) · [Earlier exact rollback](oma-12-current-exact-rollback.json) |

All 32 COR/SDK IDs in the report match the 188-row register. The original
dispositions include 31 scoped runtime witnesses and one static witness.
The 23 authority IDs and ten groups retain their applicability. C1.1 and
full BAR1M stay outside B4. The open authority covers observed venue,
Original inputs, representative WFO, Nautilus and signed-cash claims.
The model and test outcomes above support only the named input tuples and routes.
[Acceptance register](oma-12-acceptance-register.json) ·
[Authority and profile register](../convergence-owner-evidence-join.json)

## A161 · Sealed-feedback rollback

A152's two OMA checkpoint cases restored bytes in process. A161 retained
the two checkpoint cuts of the same recorded-tape sealed-feedback fixture.
The A151 writer sealed the horizon-16 and pending-callback packets. The
separate A090 process restored both packets using the same pinned ELF.
Independent readback verified the nine input hashes, both packet sizes and
SHAs, both process origins and all 16 retained files in the cleanup receipt.

The horizon-16 prefix had no published observations. Both roles reported
one batch at receipt clock 18 containing orders 10, 20 and 30. The pending
event identity, three fill postings and NAV 20,000 matched. The predecessor
created zero new roots and rejected the mismatched delivery policy.
Cleanup removed the temporary writer install and recorded 43,675,648
bytes and 913 inodes recovered. It retained the packets and their
root, suffix and caller seals. [A161 receipt](convergence-a161-sealed-feedback-rollback.json)

This closes the A151-to-A090 rollback check for that exact recorded
sealed-feedback profile. The fixed-fact late-mark checkpoint remains a
separate case. Other profiles keep their respective rollback oracles.
Final hosted evidence and release authorization follow the shared gate.
[CI gate](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

## Audit custody

The verifier used one process, a 60-second limit, 256 MiB RSS, up to 2 MiB
retained and a 5 GiB/10,000 inode reserve. It ran with repository
CPython 3.12 and `-B`. The command was `timeout 60s <repo-python> -B
.maturin/convergence-acceptance/oma-independent-6d3296f/verify.py` with
elapsed time and peak RSS captured by `/usr/bin/time`. The lane
`.maturin/convergence-acceptance/oma-independent-6d3296f/` retains the
admission, script, receipt and logs. The first checker reported a failed
order assumption between the census and JUnit. The final checker verified
the exact 37-ID multiset for each role and retained both attempts.
The successful command took 1.82 s at 23,024 KiB peak RSS. Cleanup
rehashed 282 protected files twice, found no scratch and removed zero
paths. The audit used 88,766 bytes of storage including its directory.

- `verification.json` SHA-256 `87450a2becf468347e79dd1b89b6ef35d7006a9c84679a16b5f3c4b9ed016abf`
- `verify.py` SHA-256 `95b9a8d04218011df4bb4a3f6e1b61a2032967842e3967771f752cd68b6a6d52`
- `verification.log` SHA-256 `c4f3a7101ec8900e538e8c356a979ea187f8305c100b63ac6b7604bd03ebf3b6`
