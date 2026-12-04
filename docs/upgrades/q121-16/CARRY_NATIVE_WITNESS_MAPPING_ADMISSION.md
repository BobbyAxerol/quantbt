# Carry Native And Measurement Witness Mapping

Prospective 16 November 2026 UTC, opening22:00:54, hard stop23:00:54.
New work under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[phase16.7](../../../upgrade/implement.md#q121-16-7) and detailed guide15.W04/I.
The previous pending/import-rights grant is closed; no cost/deadline is reset.
Original Carry remains27/28/FAIL, methodology/128 attempts/730D/Ridge unchanged.

## Required Work And Gates

**A. Exact original account map.** Authenticate the existing32,354-row header
index/head. Read only indexed request/account/native/supplement headers within
16 MiB, not a redundant full-journal scan. Plan all binding-object reads before
decode (encoded<=8 MiB, raw/debit<=16 MiB, per binding<=1 MiB). Join all2,536
intents to original params/window/request/native/supplement identities, retaining
the missing2535native outcome as UNKNOWN. Publish the complete compact map and
forecast before touching native payloads. This alone is not a verified metric.

**B. Two deterministic cold pilots.** After A/source/pure gates PASS, read the
earliest published IS account and earliest published monthly-forward account
by journal ordinal, not by return. At most TWO existing native packets plus
their original supplements; no account execution. Preflight their manifest/
descriptor limits first: <=32 MiB encoded original reads combined, <=128 MiB
decoded aggregate, existing packet256arrays/256 KiBheader/4 MiB caps unchanged.
Respect each original whole-packet raw/segment limit; no field/audit stripping.
Decode one account at a time and release its immutable buffers afterwards.

Use existing authenticated packed/reference readers. Check account/native/
request binding, array identities and complete/no-error capture. Extract the
original score/metadata and independently reconstruct score identity/statistics
through existing metric/reducer contracts; do not trust cached Sharpe, a copied
output_ref or serialized verification. Invalid/undefined metrics keep statuses.
An output-ref mapping that still relies on an unverified market signature is
only a candidate join, not authority to mark history verified.

**C. Pilot-driven next admission.** From actual field coverage/cost/bytes, seal
the required2,125 distinct output-ref mapping/validation roster. Bulk native
reads, verified-history import, new fit, pending objective/suffix/deployment are
NOT admitted here; give them their own measured queue/output admission next.
No rerun of the27 complete optimizers or completed accounts.

## Resources And Agents

One cold data worker/numeric thread; RSS<=512 MiB, <=600 s aggregate commands,
<=180 s/command, <=60 min wall in this fixed grant. Retained addition<=16 MiB,
synthetic scratch<=32 MiB, available RAM>=512 MiB and disk>=5 GiB+48 MiB forecast.
Raw source/export/own-output input is metered separately from native-pilot IO;
the old data/evidence remains protected and is not deleted to make space.

A disjoint source agent may implement only a focused cold-score validator and
authored tests using existing FinancialWfoScore identity and `_report`/MET math,
with an explicit finite declaration registry, never arbitrary class import.
It may write `tools/q121_runtime/carry167_score_witness.py` and its focused test
in the isolated worktree plus one <=16 KiB report. No original packet/blob/
census read, finance, optimizer, model fit, native/JIT or network. <=120 s source
commands/512 KiB exported source within600 s total. Main owns account map/pilots.
Close the source agent before the affected source seal; data execution is serial.

## Safety, Custody And Exit

Isolate package namespaces/install import and no-execution guards BEFORE codec
or financial-metric imports. Persist original read debits/data before assertions.
On failure keep the complete prefix and document a narrow successor before
recovery; do not blindly retry native reads or finance. Preserve every old FAIL,
unavailable counter, undefined measurement and INCONCLUSIVE benchmark.

Cleanup only new ignored `carry-witness-*/scratch` synthetic roots after host
PID/FD/maps and streaming protected/original7977pin checks. Latest parent is
`carry-pending-poststate-01/protected-delta.json`; never pin a still-active own
log. Only reviewed inactive reproducible scratch is disposable. Keep all source,
real evidence, artifacts, data, env/cache. Register actual free-byte/inode and
resource receipts; distinguish measured custody from whole-grant qualification.

Exit with a complete account/request/period map, exact two-pilot witness results
or precise remaining gaps, no invented verification rights, and a measured bulk
proposal. No build, new native/account/optimizer/model execution, CI/release,
phase promotion or scope reduction. Other16.7/16.8targets remain mandatory.
