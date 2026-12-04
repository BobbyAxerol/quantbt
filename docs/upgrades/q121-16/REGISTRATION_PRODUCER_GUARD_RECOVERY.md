# Core Producer Guard Race Recovery

The first producer was stopped by its monitor after4.19seconds when a temporary
setuptools wheel-staging file disappeared between inventory and stat. It had
not produced a wheel/sdist or run any consumer/account. Preserve the partial
producer directory, source/dependency freeze, intent, empty log and FAIL.

Replace the local naive byte inventory with the already shared, race-safe
`qualify.scratch_bytes` / `retained_bytes` helpers. Only FileNotFoundError for a
vanished temporary entry is tolerated there; other errors/caps remain enforced.
Allocated-block inventory is conservative and does not become reclaimed disk.
Keep exact source/README/native inputs, hashes, methodology, accounting and caps.

After a cold disappearance/ordinary-file guard check and fresh source seal,
permit exactly one replacement core producer in `producer-successor`, using a
fresh `scratch/producer-successor` subtree and distinct entry/result names.
There is no complete artifact to cold-recover. Do not overwrite/reuse the old
producer root or claim its interrupted hook PASS. This is a documented bounded
operational successor under the continuing owner authority, not a blind retry.
Only after full new producer gates PASS may the existing one target/three APF
consumer grant proceed. Original08:07:17UTC/source900/runtime900/whole1,800s and
all resource/output caps/old costs remain; no Rust build or financial execution.
