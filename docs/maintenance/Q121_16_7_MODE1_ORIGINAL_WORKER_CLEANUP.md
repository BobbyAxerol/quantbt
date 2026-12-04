# Q121-16.7 Original Worker Cold Cleanup

16November2026UTC; [report](../upgrades/q121-16/MODE1_ORIGINAL_WORKER_SOURCE_REPORT.md)
and [index](../upgrades/q121-16/mode1_original_worker_source_result.json).

Only registered ignored synthetic02/03/04scratch roots in the isolated worktree
were cleaned. Source, real data, original Carry/output FAILs, artifacts, active/
offline environments and caches were preserved. No financial or process restart.

| Round | Host PIDs before/after | Protected files | Removed files/links | Observed free delta |
|---|---:|---:|---:|---:|
| Stopped synthetic archives |190/179 |12649 |653/0 |+4915200B |
| Final remaining38nodes |176/180 |12775 |165/1 |+1224704B |

Before deleting stopped scratch,434026Bgzip tar retained all653regular files;
every archive member was read back against original SHA256. Digest:
`f052b1356f278c93ac43b8c2f4fb564b91c1cb38babcc815d4f8f08cfb8d7a5b`.
Inventories/protected hashes were durable before deletion; no followed links.
Final protection references the original manifest plus126added files, all
verified. Both rounds rechecked7977Carry pins/source/native seal.

Final scratch0; cleanup free9327554560B/5945288inodes. Pre-final-index retained
proof71618560B inside worktree145969152B; index forecast<=131072B, caps76/152MiB.
Signed free changes are filesystem observations, not proved allocation savings.
The earlier scratch cap overrun remains EXCEPTION_RETAINED; cleanup does not
turn its failed gate into PASS. Original Carry remains terminal/incomplete.
