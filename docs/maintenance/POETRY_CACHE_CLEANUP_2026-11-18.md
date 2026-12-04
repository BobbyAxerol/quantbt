# Poetry Cache Cleanup - 2026-11-18

Status: **PASS for this exact cleanup**, not a Q121 acceptance gate.
The user explicitly extended cleanup to Poetry environments/cache. No service,
kernel, optimizer, account, native build, CI or release was started/stopped.

## Removed And Retained

Removed two inactive environments:

- `/root/.cache/pypoetry/virtualenvs/alpha-dashboard-NG3FXvXO-py3.10`
  (81 distribution records).
- `/root/.cache/pypoetry/virtualenvs/bavar-bled-quant-2_Gncj-0-py3.12`
  (100 distribution records).

Also removed 245 HTTP cache files under
`/root/bobby/.cache/pypoetry/cache/repositories/_default_cache/_http/`.
Each cached response body was streamed and SHA-256 matched to a retained
artifact under `/root/bobby/.cache/pypoetry/artifacts/`; no sole offline
distribution was removed. Matching body payloads totalled 1,137,493,995 bytes.

Preserved primary/project/tooling environments, Poetry itself, all offline
artifacts, project manifests/lockfiles, Jupyter kernelspecs and Poetry's
`envs.toml`. Scientific evidence, exact native/core artifacts, private data,
Git changes and active Codex session/history were untouched. An initial
read-only discovery stopped on the regular `envs.toml` registry file; the
subsequent directory-filtered inventory completed before any deletion.

**A removed environment needs dependency reinstallation before use. Restarting
a Python kernel alone does not recreate it.** Package names/versions and
filesystem inventory were retained locally; exact reconstruction has not been
tested or claimed. No kernel repair/reinstallation was performed.

## Verification

The one-shot plan was sealed before mutation. Host preflight checked 165 other
PIDs and found no owners of the removal roots. Paths, node types, filesystem,
inode/stat identity and disjointness from 81,273 protected project paths were
checked. Removed 44,039 inventory entries without following symlinks.

All 7,779 selected preservation digests matched before/after, including Git
status/diffs, current native wheel, retained editor files, all Poetry artifacts,
project manifests/locks and environment/kernel metadata. This is not a fresh
hash audit of every historical evidence file or completion of Q121 custody.

## Measured Result

| Measurement | Bytes |
| --- | ---: |
| Reviewed target allocation | 7,679,135,744 |
| Available immediately before unlink | 9,009,266,688 |
| Available immediately after unlink | 16,688,119,808 |
| Observed filesystem increase | **7,678,853,120 (7.151 GiB)** |
| Headroom above the unchanged 5 GiB reserve | 11,319,410,688 (10.542 GiB) |

Free inodes increased from 5,876,119 to 5,920,158. Concurrent writes and the
cleanup journal affect the observed delta; it is not an exact long-term net
saving. Inventory took 36.911 seconds; execution/verification took 23.528
seconds. Retained cleanup files occupied 1,396,736 bytes before this report,
within the 32 MiB budget; no scratch environment was created.

At approximately 20:49 Asia/Saigon, available disk was 15.54 GiB. Remaining
Poetry files occupy approximately 1.09 GiB, principally retained offline
artifacts plus repository metadata and empty HTTP directory structure.

## Local Evidence

Ignored lane: `.maturin/maintenance/poetry-cleanup-20261118-01/` contains the
script, sealed inventory/package list, duplicate-body witnesses, entry,
compressed unlink journal and result. Historical cleanup/evidence was not
rewritten or counted again.

Plan SHA-256:
`90408fe6e2a1510a8e0a5467b7fa3a3054bfb19e2e3dc9eb807423031e3128f2`.
Result SHA-256:
`644f54890a0734e7d9b8fca4213d2edb62d708d82c4b16c229dd65cfc40a121e`.

This operation does not resume the blocked Q121 goal or renew expired runtime
grants. A subsequent run still needs its own peak forecast plus disk reserve.
