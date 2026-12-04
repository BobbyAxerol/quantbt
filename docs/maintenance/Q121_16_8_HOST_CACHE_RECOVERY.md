# Docker, host cache and recent growth audit

25 November 2026 UTC. Owner explicitly expanded resource recovery to Docker
and other host caches, then requested continuation of pending acceptance.

## Findings and plan

- Docker default local daemon: build cache **0 B**, no buildx plugin. All image
  identities are referenced by existing containers. The summary's image
  reclaimable percentage does not justify removal. Keep images, all six
  containers and all three volumes, including the currently unlinked dashboard
  and PostgreSQL data volumes. Docker/containerd occupy about4.65GB together;
  container logs and system journal remain. No prune/stop/restart was needed.
- VS Code has four server installations and duplicate extension versions.
  Keep the newest two servers, every registered extension and its current
  cached VSIX for offline restoration. Remove only two older server payloads,
  four extensions explicitly marked obsolete and absent from extensions.json,
  and three corresponding obsolete VSIX files. Preserve parent server logs/PID
  files, settings, User/globalStorage/workspaceStorage and session history.
- Codex session history occupies about6.60GB. One4.92GB file was last modified
  on24November and was created on4November. Keep it: it contains conversation
  history. System journal occupies4.30GB and is also retained.
- Files with24November mtimes currently occupy5.29GB in Codex sessions and
  2.59GB in VS Code; QuantBT .maturin files with20--25November mtimes occupy
  about2.88GB. These are current unique-inode allocations grouped by mtime,
  **not exact daily net growth**. No historical size baseline was available;
  creation times and retained metadata prevent calling an old large file a
  newly created24November cache. Docker build cache is not the growth source.

## Executed recovery

Removed23,474 reviewed payload/link entries in9 exact roots. Every root was
inactive under host PID/FD/maps checks,155 processes before verification and
156 immediately before removal. No service or other repository was changed.
Retired editor versions require their packages again if requested later;
the two latest servers and current offline extension packages remain.

| Measurement | Bytes |
|---|---:|
| Available immediately before removal |6870581248|
| Available after second full verification |10284621824|
| Observed available-byte increase |3414040576|
| Reviewed last-link file allocation |3411488768|

Observed incremental recovery is **3.180 GiB**; available space is **9.578 GiB**
at worker verification. This does not recount previous485MiB/1.466GiB recoveries.
Metadata, receipt writes and unrelated host activity explain differences from
inode-block estimates; later documentation/acceptance writes are separate.

Two full SHA-256 reads each verify366,117 protected files/11,625,760,699 bytes:
all inherited source/artifacts/old FAILs/logs/adaptive returns and35,139 retained
editor files. The original working-tree patch and dirty/untracked status match
after cleanup. Inventory63.724s, worker340.073s, conservative other allowance600s
fit1800s/512MiB/96MiB; worker peakRSS201375744B. The5GiB reserve remains.

Private lane `.maturin/q121-16-8/attempt-002/host-cache-recovery-01` retains exact
old payload hashes/metadata, registry selection, preserved editor pins, Docker
baseline/successor inventory, growth/birth-time audit, deletion journal, both
full reads and result. Protected delta SHA-256:
`7acd4e326362684a74d1455bfdbc4f6f3624fff19efd56949b19e91735551a69`.
Terminal/publication/post-commit custody binds this report and completed logs.

This cleanup ran no account, optimizer, test, producer, native build, CI or
release. It admits no financial PASS. Next is the separately registered final
source/original-packet accounting-outcome readback, followed by one offline
core wheel/sdist producer and two exact installed consumers. All six broad
execution workstreams remain OPEN; no default/remote release promotion.
