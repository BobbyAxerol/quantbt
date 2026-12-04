# Editor Cache Cleanup - 2026-11-18

Status: **PASS for the exact cleanup below**, not a Q121 acceptance gate.
User requested unused-resource cleanup. No production, accounting, alpha,
optimizer, native build, CI, release or service-stop operation was performed.

## Reviewed Inventory

| Removed Item | Allocated Bytes Before Cleanup |
| --- | ---: |
| Four obsolete VS Code Servers: 1.139.1, 1.143.0, 1.143.1, 1.144.0 | 2,671,144,960 |
| Three obsolete downloaded VSIX archives, already installed | 443,121,664 |
| Total reviewed allocation | 3,114,266,624 |

Exact server directories under `/root/.vscode-server/cli/servers/`:

- `Stable-04c0d99f4fb0d8afe6ce4f0c58e31e183ac3e4b1`
- `Stable-2d0b7506a36c1d6db9a466440131a8e01eab2289`
- `Stable-e646868227c3e3a9e3f24277c8c7220be42c0be7`
- `Stable-2c33b50b16c472efe58357d1d2a8a5414bc23fbf`

Exact archive files under `/root/.vscode-server/data/CachedExtensionVSIXs/`:

- `openai.chatgpt-26.1021.22027-linux-x64`
- `openai.codex-audio-26.1021.22027`
- `ms-python.vscode-python-envs-1.42.0-linux-x64`

Each archive's package identity/version matched its installed extension.
Installed extensions were not removed. VS Code Servers 1.145.0 and 1.146.0
were retained. Reconnecting a client requiring a removed server version may
require downloading that server again.

## Execution And Preservation

- Sealed inventory before mutation; checked exact paths, node types, filesystem,
  inode/stat identity and lack of overlap with 81,273 protected project paths.
- Host preflight checked 161 other PIDs: no owners of the seven removal roots.
- Removed 17,640 inventory entries without following symlinks. No process killed.
- All 7,523 preservation digests matched before/after: Git status and staged/
  unstaged diffs, the current native wheel, project environment configuration,
  retained server files and relevant installed extension package metadata.
- This is a disjoint-path check plus selected hash verification, not a fresh
  hash audit of every historical evidence file or completion of Q121 custody.
- Primary/tooling environments, Poetry virtualenvs, offline dependency caches,
  scientific evidence, exact distributions, private data and active Codex
  session/history databases were left untouched. Historical dedup was not repeated.

## Measured Result

| Measurement | Bytes |
| --- | ---: |
| Available immediately before unlink | 5,905,620,992 |
| Available immediately after unlink | 9,016,836,096 |
| Observed filesystem increase | **3,111,215,104 (2.898 GiB)** |
| Reserve retained | 5,368,709,120 (5 GiB) |
| Headroom above reserve at receipt | 3,648,126,976 (3.398 GiB) |

Free inodes: 5,858,508 before; 5,876,146 after. Concurrent writers and the cleanup
journal affect the filesystem delta; allocation is not an exact net saving.
Inventory took 45.174 seconds; execution/verification took 11.849 seconds.
Retained cleanup files occupied 3,649,536 bytes before this report, within the
8 MiB budget. No scratch environment was created.

## Evidence And Scope

Local ignored lane: `.maturin/maintenance/cleanup-20261118-01/`.
It retains the one-shot script, sealed compressed inventory, entry, unlink
journal and result. Plan SHA-256:
`e77e89359acf4ffdc38fc84a10bd51fdf4a47bf16d67d4b100f52b5e4c785942`.
Result SHA-256:
`01bf66b3195569d608514bb7943324fe4e327d3d8c1fb5a07e5864d621c79ff0`.

At 2026-11-18 20:40 Asia/Saigon, available space remained approximately
8.40 GiB. Disk admission must still be measured against each next run's peak
forecast plus the 5 GiB reserve. This cleanup does not resume a blocked goal,
renew expired runtime grants or certify remaining Q121 work.
