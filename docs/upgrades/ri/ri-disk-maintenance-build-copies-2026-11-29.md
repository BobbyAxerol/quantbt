# RI disk maintenance follow-up — 29 November 2026 UTC

This pass removed 5,560 files in 24 disposable roots and reclaimed
111,652,864 bytes (106.48 MiB) on the QuantBT filesystem. Free space
rose from 5,392,437,248 to 5,504,090,112 bytes. Free inodes rose from
5,635,811 to 5,641,922. The measured delta includes released
directory allocation. The files themselves occupied 109,395,968 bytes.

The exact inventory names 23 QMS setuptools `build/lib` directories.
Every file matched both the retained staged source and its wheel.
The two files in the superseded Mode 5 V4 native overlay matched
its retained native wheel. The host check covered 74 readable process
contexts. The 538,801-entry Q121 /94 index contained no removed path.
The two Git worktree fingerprints, the current native import and
6,074 protected SHA-256 hashes matched after cleanup.

The staged source trees, retained archives, regression environments,
historical pair environments, offline dependencies and failed-attempt
evidence remain available. The old PRE-E06-05 generated test fixture
remains because its own cleanup receipt protects it. Large original
accounts, market data and archived reports remain in custody.

This closes the follow-up cleanup phase. The exit measurement leaves
129.11 MiB above the 5 GiB reserve. APF core qualification still
requires its run. Parquet also needs an environment with `pyarrow`,
whose retained wheel contains about 150 MiB uncompressed. Q121 /95
still requires the producer handoff.
[Prior cleanup](ri-disk-maintenance-2026-11-29.md) ·
Exact file inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-build-copies-2026-11-29/inventory.json`) ·
Machine receipt (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-build-copies-2026-11-29/receipt.json`)

Machine receipt SHA-256
`9325cc6945a444e885f7ea53fee853dc267fa67bdbc3e40ada33c6f208bee989`.
