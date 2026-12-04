# One Normalized-Read Successor Activation

## Owner Grant

Owner explicitly approves one activation of the registered W0/W1 successor:
maximum78.90s and32MiB total normalized expansion, no native/account. This
activates a previously qualified input-preparation command, not financial
execution, a fresh budget or a change to the historical registration receipt.

Registration SHA256:
`8ed7e73588640b1d0342388d74e4b031512b445f0356939e0d6ce565560eecda`.
Entry SHA256:
`9acaa2451bad842715d3db04230d06cb2bc8fa54afdb790944d27c7cfaf71147`.
Source baseline: commit `22e72a9`; original source/preparation/FAIL receipts
and all sealed executable bytes stay unchanged.

## Exact Command And Budget

```sh
/root/bobby/pool_alpha/.venv/bin/python -B -m tools.q121_runtime.preparation165_control normalize
```

- One command, no automatic retry/resume or replacement. Its registered exact
  time allowance is78.897047699s, within the rounded owner approval.
  Prior charged time521.102952301s remains in the600s command budget.
- W0:10,629rows; W1:11,387rows. One gzip decoder/open intent per window,
  16MiB/window,32MiBcombined; preserve source hashes and source ordinals.
  No archive or public trade decoding, no HTTP/download.
- Durable read reservation precedes open. Interrupt/failure retains full
  outstanding debit and partial stage/checkpoint evidence. Historical upper
  debit1,798,934,685B; fully reserved future upper1,832,489,117B<2GiB.
- One worker/numeric thread, owned RSS<=2GiB, scratch<=64MiB, combined limited
  retained<=16MiB, phase nonraw<=96MiB, raw+scratch<=512MiB. Reserve disk
  >=5GiB+512MiB, available RAM>=512MiB, free inodes>=10,000.
- Reuse original K01/K02 seals only after exact canonical checks. Preserve all
  HELD FX/output conditions; typed inputs do not certify fills or accounts.
  Core/Rust/API/economics/fees/risk/clocks/defaults are not edited.

## Admission And Cleanup Inventory

Preflight verifies5,066pins and the unchanged executable inventory; current
164cases/9subtests and synthetic profile receipts are reused, not rerun.
No normalize intent or activation exists before this owner grant is recorded.
At preflight: disk free12,517,666,816B, available RAM6,978,301,952B,
free inodes6,204,342, scratch0; combined limited retained7,999,488B.

Retain create-only activation, normalize intent/log/receipt, parsed row
checkpoints, debit/stage chain, request/lowering blobs and all prior evidence.
Only disposable root:
`.maturin/q121-16-5/attempt-001/scratch/preparation-successor-05`.
After the command is terminal, host PID/FD/maps and the stable owner lock must
precede cleanup; preserve source/artifact/data/all evidence hashes. New cleanup
and execution receipts use distinct names, never overwrite synthetic closeout.
No environment, data, artifact, service or broad cache deletion is authorized.

See [phase](../../../upgrade/implement.md#q121-16-5),
[preparation scope](PREPARATION_SUCCESSOR_ADMISSION.md),
[qualified predecessor](PREPARATION_SUCCESSOR_REPORT.md),
[guide09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09)
and [data companion6/12](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
No observed/calibration, native or whole-phase PASS follows from this command;
Q121-16.6/CI/push/release remain inactive.
