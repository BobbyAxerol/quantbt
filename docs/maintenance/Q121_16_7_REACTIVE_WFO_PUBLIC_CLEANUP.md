# Q121-16.7 Reactive Public WFO Cleanup

18 November 2026 UTC. Two separate **host-checked scratch generations** removed;
original failed/passing receipts and all financial evidence stay.
[Report](../upgrades/q121-16/REACTIVE_WFO_PUBLIC_CONTROLS_REPORT.md),
[machine index](../upgrades/q121-16/reactive_wfo_public_controls_result.json).

| Measurement | Main controls | Publication pure successor |
|---|---:|---:|
| Host PIDs checked | 146 | 151 |
| Protected paths at first full hash check | 81,215 | Same final custody chain |
| Authorized document preimage transitions | 1 | No source/account mutation |
| Inactive regular files removed | 5 | 2 |
| Internal symlinks unlinked without following | 3 | 4 |
| Observed free delta | +6,279,168 B | +2,150,400 B |
| Scratch after cleanup | 0 | 0 |

Only `.maturin/q121-16-7/attempt-001/reactive-wfo-public-controls-01/scratch`
was disposable. The second generation existed only for writer tests after the
first cleanup. The absent-root cleanup preflight failed before deletion and
remains a failure, not one of these successful receipts. Directory sizes are
not called recovered disk or net task savings.

First full protected check read 1,032,162,898 bytes, below 32 GiB, with image HWM
57,704,448 bytes. The remaining final pass checks exact publication transitions
and original protected artifacts/source/evidence; its terminal receipt is
`.maturin/q121-16-7/attempt-001/reactive-wfo-public-controls-01/final-custody-result.json`.
Wheel/ELF, full public/native packets, errors, source preimages, JUnit, private
data/alphas, environments and offline dependencies remain. No historical dedup
was repeated, services stopped or accounts rerun. Fresh exact-wheel staging is
required for later native use. These cleanups do not qualify remaining WFO,
16.7/16.8 or release gates.
