# Packet A V2 Final Custody

**PASS_HOST_CLEANUP / PASS_FINAL_RESOURCE_INVENTORY / OLD_EXCEPTIONS_RETAINED.**
See the [final report](../upgrades/q121-16-5/NIGHT_PACKET_A_V2_FINAL_REPORT.md)
and [facts](../upgrades/q121-16-5/night_packet_a_v2_final_result.json).

First finalization receipt `N09/cleanup-closure-01.json`: host180/179PIDs,
4599protected files,41scratch inventory roots archived/read-back; removed
108982272allocated scratch B, observed free+92311552B, scratch0. Source/archive
allocation exceptions remain unchanged; global144MiB/phase256MiBwere not exceeded.

Successor `N09/cleanup-closure-02.json`: host178/176PIDs,4653protected files;
removed7544832allocated scratch B, observed free+7081984B, scratch0. Only the
newly registered inactive source-test scratch was removed. Both receipts remain
immutable; no old failure, native packet, artifact, source, data, dependency
cache, active environment, notebook or service was removed.

Final all-role inventory PASS at40/16/82/6MiBallocations: N0641619456B,
N0715675392B,N0827049984B,N094182016B; total88985600B<144MiB,
phase173879296B<256MiB, disk free10447953920B, scratch0. This snapshot precedes
its own small metadata receipts; their post-command resource guard also PASSed.
Historical N07certificate/archive role overages are explicitly retained, not
retroactive resourcePASS. No further finance or phase16.6was authorized.

Native staging directories were archived and removed. Future use requires fresh
exact-artifact staging and a new applicable grant; version equality alone does
not restore a cleaned target. Read-back archive hashes, exact wheel/core source
origins and every prior PASS/FAIL remain linked by the machine summary.
