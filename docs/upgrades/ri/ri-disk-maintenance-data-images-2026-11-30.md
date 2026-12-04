# RI data, image and build-cache review — 30 November 2026 UTC

The third cleanup pass reclaimed **6,508,544 bytes (6.21 MiB)**.
The three passes recovered 143,089,664 observed bytes (136.46 MiB)
across their independent cleanup intervals. Available space rose from
5,487,235,072 to 5,493,743,616 bytes during this pass. Free inodes
rose from 5,641,835 to 5,641,928.

| Reviewed resource | Disposition |
| --- | --- |
| Build and test caches | Removed 71 historical Numba sidecars, 19 Python bytecode files with source counterparts and one font cache. |
| Historical native extraction | Removed two exact Mode 5 package members after both matched the retained G01 wheel. Reinstall from the retained wheel to use that historical package again. |
| Docker images and build cache | The local daemon reported 0 B of build cache. All four listed images had container references. Two running collectors also used an older image identity. The containers and volumes stayed available. |
| Test datasets and renders | The retained ETH orderbook capture, local real-review witnesses and reported renders are research or test evidence. The failed synthetic queue fixture has an explicit retention receipt. They remain in custody. |

The host check covered 76 readable process contexts. The 93 retired
files were outside the Q121 /94 custody index. The two Git worktree
states, current native import and 29 protected hashes matched after
cleanup. Current environments and offline dependencies were retained.

At cleanup exit 119.24 MiB was available above the 5 GiB reserve.
That meets the 24 MiB serial APF core forecast. Parquet still needs
an environment with `pyarrow`. Q121 /95 still needs its producer
handoff.
Exact inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-data-images-2026-11-30/inventory-final.json`) ·
Machine receipt (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-data-images-2026-11-30/receipt.json`) ·
[Original market capture custody](../../maintenance/Q121_16_5_ONE_DAY_SOURCE_CLEANUP.md) ·
[Visual evidence](../q121-16/DOMAIN_NATIVE_VISUAL_REPORT.md)

Machine receipt SHA-256
`f1d4226ddbaf6b9ad4bcc2838fef68315adac930d86b764baed7a2c7f9f1eacd`.
