# Named-Open Initialization Recovery

18 November 2026 UTC. The first initializer stopped before source mutation or
account launch: the prior custody map does not contain `docs/fast_intrabar.md`.
Two subsequent dependent commands were incorrectly submitted despite that
failure; both stopped for missing initialization/registration, before launch.
Keep the failed source/partial archive, all three errors and a conservative
10-second debit. Do not describe those dependent commands as qualified gates.

Recommended in-scope correction: paths actually in prior custody must retain
their exact expected hash. A newly protected tracked doc must instead match
the exact current Git HEAD blob before its first archived preimage. This does
not waive any protected path. Preserve the unrelated owner plan line when
reconstructing its HEAD preimage and verify that hash against prior custody.
Write a separately named complete preimage archive; retain the partial one.

The 60-minute deadline starts at the original admission file creation, not
recovery time. Count the failed prelaunch debit in the unchanged 600 seconds.
Seal only after initialization succeeds; launch only after seal succeeds.
No production/Rust patch or account has occurred yet. All scope, account,
output/RSS/disk caps and the required original-reference reproduction remain.
