# Historical Evidence - Exact Immutable Dedup Convention

Prospective supplement to [capacity admission](CARRY_CAPACITY_RECOVERY_ADMISSION.md),
under its same deadline and budgets. No finance. Main source implementation and
synthetic gates precede the exact operation; no new delegation writes.

The authenticated original inventory has562saving groups, all mode0644; none is
already read-only. Blind hardlinking would therefore create writable aliases and
is rejected. The proposed explicit convention is **sealed read-only historical
evidence**: only complete matching groups whose every basename is `decisions.json`,
`dossier.json`, `paths.npz`, `fills.json`, `campaigns.json`, or the HMA/HASH/VWAP
`design-A-*.json`/`17-design-A-*.json` source snapshots. Only the two originally
inventoried ignored roots apply. Exclude external inode links, any xattrs/ACLs,
different uid/gid/mode, symlink components, changed files and all other names.
Never change alpha Python source, data packs, current outputs or environments.

Before mutation persist a private exact plan bound to the old inventory's
encoded/decoded SHA and every original path/stat/hash. Recheck current metadata,
host PID/FD/maps inactivity and absence of the runtime owner lock. Under the
exclusive runtime owner, independently read SHA and compare complete bytes
before each replacement. Seal each participating original inode from0644to0444;
do not claim mode/stat/inode/mtime preservation. Original distinct timestamps
and inode metadata remain in custody. Canonical member timestamps replace the
other members' live metadata; any stat/inode cache is invalidated. Old receipts
continue to describe their original capture, not current inode layout.

Only byte-identical historical payloads may share the canonical read-only inode.
Create a no-follow checked temporary hardlink beside each target, verify it
points to the open canonical inode, then atomically replace that exact checked
target and fsync its directory. Journal intent before mode/publication changes
and completion afterward. A failure leaves readable byte-identical paths and a
durable prefix, not a whole-operation PASS or automatic retry/rollback claim.
Never unlink an unknown temporary path. Verify all original paths' size/hash,
read-only mode and shared-inode census after publication; retain original
inventory, plan, full journal, failure/output and source pins. No content writes
or numeric transformations. Read-only is the declared archived-evidence access
contract, not protection against privileged malicious writes; any future editing
must first make a new independent copy, not chmod/write the shared inode.

Read cap32GiB, metadata caps unchanged; operation<=600seconds within1,200seconds
cumulative. Actual free delta is separate from proved last-link allocation
released. Host qualification/cleanup and protected source/artifact hashes are
mandatory. Any further scratch retirement needs its own exact inventory and
dependency checks before deletion. Full Carry still needs a distinct admission.
