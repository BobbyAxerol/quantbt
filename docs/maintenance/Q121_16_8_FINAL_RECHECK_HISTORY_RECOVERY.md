# Final acceptance recheck and lossless Codex history recovery

25 November 2026 UTC. **NAMED_FINAL_GATES_COMPLETE / SIX_BROAD_WORKSTREAMS_OPEN**.
The owner requested final regression, cold accounting/outcome readback,
wheel/sdist and cleanup, plus recovery of the large historical Codex session.
The earlier resource-stop pending list is historical for the named Python V4
option; it does not override the completed successor terminal.

## Acceptance and current source

The [final report](../upgrades/q121-16/ADAPTIVE_DCA_FINAL_ACCEPTANCE_REPORT.md)
and [structured result](../upgrades/q121-16/adaptive_dca_final_result.json)
remain current at source commit`920bd4648528db84901956a733b307cdd2eb037f`:

- 1,090 source tests and architecture pass;431 pure tests pass per exact wheel
  and sdist-wheel target. These completed gates are reused, not rerun here.
- 48 complete actual-fill returns,42 audit/6 score,109 audited fill facts,
  192 position/NAV marks and1,821 literal accounting assertions are qualified.
  Score-only closed outcomes remain unavailable. All124 completed prior
  outcome/accounting public invocations and42 cycle/portfolio returns have
  current cold readback with the documented installed reductions. Original
  failed/incomplete results and missing partial facts remain explicit.
- Current668-member core wheel/sdist-derived wheel SHA-256 starts`3edfeec4`;
  sdist`4676b507`, unchanged native wheel`496e22f3`. The exact artifacts and
  full source/evidence chain were read again; no financial account, build,
  native/JIT execution, optimizer or dependency installation occurred here.
- The original exit seal is
  `2842643a79a8f1604c95548beb463b7d940087fb1432bee3b2b097700a5a2631`;
  its final validation is
  `223a370274bb027f474e0c33ae3334f6e1af37a3aacf1d31c242a02ca7aa0941`.
  Both full inherited SHA reads in this recovery pass:366,713files /
  11,665,924,382bytes each, including their late append-only custody.

Acceptance applies to explicit Python V4`actual_fill_vwap_v1`, declared ladder,
full eligible fills and exclusive-symbol ownership under modeled OHLC/OLHC.
It is not an observed venue/tick chronology certificate or a new default.

All six broad groups remain **OPEN**: V2/V3/legacy DCA; Rust/Nautilus cycles;
general adaptive/partial-liquidity DCA; concurrent strategy inventory/PnL;
portfolio target combined with TP/limit; wider continuity/composition/ownership/
cost and whole16.7/16.8 acceptance. Register181selected/3limits/126OPEN,
16.6scoped closed andR05numericalINCONCLUSIVE remain unchanged. Arb/orderbook/
other FFI work remains deferred. No CI/release/push/default promotion.

## Why the 4.58 GiB file matters

Thread`019e9baf-548f-7873-93a5-352cea03cf87` is the older QuantBT conversation,
not disposable build cache. Its JSONL contains4,920,139,189bytes and667,914
newline delimiters, last updated24November22:56:07UTC. Its session
header dates from6June; filesystem birth is4November. Filename, birth and
last-write dates describe different events and do not establish daily growth.
The active continuation is the distinct`01a20fc7-...` session.

The full history is preserved byte-for-byte in private cold storage:

`/root/.codex/cold-history-recovery/2026-11-25/rollout-2026-06-06T06-46-59-019e9baf-548f-7873-93a5-352cea03cf87.jsonl.gz`

Original SHA-256:
`cd810d72f0f7265a555a8b38ea3cba2109423f67b27fc399dd87d05e8e94edc8`.
Gzip SHA-256:
`3b638aa577ab341a4505574b35feed9b9c25fe85a895df4f12391361748f35b7`.
Compressed size2,042,824,639bytes, approximately1.903GiB. Full decompression
matches original hash, byte count and newline count. The private manifest,
original thread metadata and restoration helper are retained beside it.
Archive/helper/manifest and directory entries were fsynced before retirement.

Host PID/FD/maps checks found no history owner or writer lock:154processes at
entry and153immediately before retirement. A fresh full original hash and
unchanged inode/size/mtime/index timestamp were checked before unlinking only
that original JSONL. Codex SQLite/index/config/attachments and the active
continuation were not modified by this procedure.

This is manual lossless cold storage. The old thread requires restoration
before reopening in Codex; gzip is not claimed to be transparently supported.
The [official app-server archive operation](https://learn.chatgpt.com/docs/app-server)
moves JSONL to an archive directory; that operation alone does not compress it.
No native archive/delete/compact API or descendant-thread operation was used.

Restore the exact original path before opening the old thread:

```bash
/root/bobby/pool_alpha/quantbt/.venv/bin/python -B /root/.codex/cold-history-recovery/2026-11-25/restore.py
```

The helper verifies archive and restored SHA/size, restores original mode/mtime,
refuses an existing rollout/writer lock and keeps the compressed archive.
It requires original size plus5GiB free reserve and does not edit SQLite.
Synthetic byte/mode/mtime restoration, overwrite refusal and corrupted-hash
refusal pass; the real archive separately passed full decompression readback.

## Actual recovery, custody and exit

Available bytes before compression10,238,898,176; after original retirement
13,111,185,408. **Observed net recovery2,872,287,232bytes, approximately2.675GiB**,
including the retained archive and intervening host writes. The unlink itself
released4,920,143,872allocated bytes; this is not the net recovery. This new
delta is separate from the earlier3.180GiB obsolete-editor cleanup and
74,539,008bytes of final-consumer scratch retirement.

Docker build cache remains0B. Existing images/volumes/containers are retained;
the summary's image reclaimable percentage does not authorize their deletion.
Final consumer roots and restoration self-check scratch are absent. All source,
financial evidence/FAILs/logs, exact artifacts, environments and offline
dependencies remain. No extra disposable cache was admitted for deletion.

Private receipts are in
`.maturin/q121-16-8/attempt-002/codex-history-recovery-01`: admission,
original/archive verification, durability/metadata snapshots, retirement,
two full hash reads and terminal. A prelaunch Python syntax failure, original
script and log are retained; its narrow newline correction executed no retry
of financial or completed work. Compression plus full readback257.050s;
full protected reads149.426s/166.135s remain within the separate1800s lane,
512MiB RSS,3GiB archive allowance and5GiB reserve. Original adaptive-lane costs
and outcomes are unchanged. The publication delta/final validation bind this
report and the exact phase-journal update; post-commit custody records the
actual local documentation commit and preserves the owner's unrelated changes.
