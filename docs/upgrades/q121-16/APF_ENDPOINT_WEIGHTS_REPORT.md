# A121-17 Endpoint Priority Audit Qualification

24 November 2026 UTC. Existing Q121-16.8 and
[prospective admission](APF_ENDPOINT_WEIGHTS_ADMISSION.md), under the
[completion execution contract](COMPLETION_EXECUTION_CONTRACT.md).
This is one exact missing software contract, not a new economic study.

## What Changed

`APFEndpointWeights` declares immutable named priorities for `mean_return`,
`max_drawdown`, `loss_es`. Each is finite in[0,1]; sum1 within relative1e-12,
without normalization or defaults. Registration/review V2 retain original and
current vectors. A registered weighted analysis requires explicit current
weights before source work or cache lookup. The current choice has a separate
cache binding. V1 cannot contain the new field; V2 cannot omit it.

**These are audit priorities only.** They do not weight an estimator, combine
incompatible units, allocate capital, alter CI confidence or change the
canonical materiality/verdict. The implementation does not promise that a
chosen priority vector has economic value. Researcher policy is not promoted.

Actual API/CLI changes are additive. Omitting the option retains exact V1
serialization/identity and default reports. With a declared accessed result,
the literal0.6/0.2/0.2 to0.2/0.4/0.4 revision receives
`EXPLORATORY_POST_OUTCOME_REVISION`. Missing chronology remains unverified;
introducing priorities under a V1 registration does not retroactively freeze
them. Private JSON retains both vectors; public JSON hides them and private
identities/reasons. Markdown explains the audit-only limitation.
See [API and CLI usage](../../diagnostics/APF_RESEARCH_REGISTRATION.md).

## Actual Proof

|Proof |Result and scope |
|---|---|
|Source tests |85 PASS:61 finite new endpoint cases,24 existing registration cases; schema/copy/pickle/ownership/cache/pre-work rejection/redaction/materiality. |
|Literal decisions |Eight supplied interval cases, each under both vectors; actual unchanged decision function preserves crossing-zero INCONCLUSIVE, registered hurdle and risk margins. These are decision controls, not new estimated bootstrap intervals. |
|V1 baseline |Genuine pre-edit plain/matching/revised outputs captured. Replacement source comparison and all three API/CLI audit routes match private/public JSON, Markdown and identities exactly. |
|CLI |Actual source and two exact artifact routes read versioned JSON and directory evidence; each matches its API. Missing recipe/registration reject before APF dispatch. |
|Artifacts |One offline core wheel/sdist producer and one sdist-derived wheel; all package members, RECORD, metadata, source and privacy checks pass. Direct and derived wheels have identical SHA. |
|Installed targets |Two fresh outside-checkout targets from exact RECORD-verified wheel extraction, with target-only production import lock and full member/origin checks. Real optional initializer/export and core/native handshake pass. No claim about an OS installer or remote platform matrix. |
|Review |Independent read-only scoped review found no actionable issue; it did not execute consumers or certify economics. Architecture gate PASS. |

Core wheel SHA-256:
`ee1159e62510bbc2fdc71ea335d1fdabde911aefc24247931aa1c7803f4028ff`.
Sdist:
`bb3cf9c2230092eb279d0a55121a6aea4400e4a2cae59ced06e26f0d3b477170`.
Reused native0.4.4:
`d8f8c07a5393602cd45a7e644aedc67264738b176b8a3b129ae9ce0c6416d50c`.
Versions remain unpublished core1.2.1/native0.4.4. Only affected core APF
audit/dispatch/render/CLI proofs were invalidated; old accounts and native
economics were not replayed. Other final artifact applicability stays open.

## Work And Failure Custody

The source suite observed53 APF attempts,31 analysis builds,54 normalizations,
38 successful returns and zero fits. Some attempts intentionally reject before
work; attempts are not interchangeable with builds or simulated accounts.
Each additional source/installed API-CLI audit has8 attempts,6 builds and6
normalizations, including cache/rejection controls. Complete returned private/
public JSON and Markdown were saved before assertions; nothing was truncated.
There were **zero financial accounts, optimizer proposals or model fits**.

The initial V1 comparison failed because in-memory tuples were compared to
JSON-decoded lists. A zero-analysis cold diagnosis confirmed canonical JSON
and identity equality. Exactly one source-only replacement saved full output
before assertion and passed. The original failure and its missing full return
capture remain UNCERTIFIED; it is not converted into a passing cold recovery.
The early successor note's “six normalizations” was a conservative forecast,
not retained actual telemetry for that failed call. Successful baseline and
replacement each report3 builds/2 normalizations; the failed attempt retains
3 known calls and normalization count UNKNOWN, upper bound6, never measured0.

Authoritative node IDs, outputs, work/resource ledger and immutable original
four A121-17 fields are in [the decision index](apf_endpoint_weights_result.json).
Local evidence is retained under
`.maturin/q121-16-8/attempt-002/apf-endpoint-weights-01`.
Host ownership, two full protected reads and exact scratch/target cleanup have
their own required terminal receipt in that index; these are not inferred from
test success. Old guides, data, private alphas, accounts and artifacts remain.

## Disposition

`SATISFIED_SELECTED_APF_ENDPOINT_AUDIT_PROFILE`: the exact missing A121-17
post-outcome endpoint-choice behavior is implemented and tested, alongside
literal unchanged threshold/inconclusive controls. Original reviewer shards
and earlier partial receipts are preserved as historical inputs, not rewritten.
This is not full310-record/734-field/five-manifest acceptance, remote/observed
fidelity, weighted inference, independent OOS, economic superiority or release
approval.16.6 stays scoped complete;16.7/16.8 remain open. R05 remains
INCONCLUSIVE under its accepted conditional local exception.
