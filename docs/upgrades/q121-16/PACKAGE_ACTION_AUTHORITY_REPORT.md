# Native package action outcomes and process continuation

27 November 2026 UTC. [Admission](PACKAGE_ACTION_AUTHORITY_ADMISSION.md),
[ADR27](../../adr/ADR-Q121-027-native-package-action-authority.md),
[result](package_action_authority_result.json). Scoped acceptance requires
`package-action-authority-27/exit-custody.json`; this report alone is not a
whole-program receipt.

`FinancialActionPlanV3` binds actual native package membership before execution
through the existing event endpoint. Each action owns one disjoint physical
account and one client sequential trade package. Reporting joins original
package audit membership, exact readonly native buffers, actual orders,
client terminal knowledge and every existing cash/resource/position/carry
obligation. V2 package IDs remain labels. Select the new contract explicitly:

```python
from quantbt import FinancialActionPlanV3, FinancialActionScopeV1, QuantBTEndpoint

plan = FinancialActionPlanV3(
    actions=(FinancialActionScopeV1(
        action_id="strategy-a", strategy_id="strategy-a",
        accounts=(7,), package_id=91,
    ),), reporting_currency=0,
)
result = QuantBTEndpoint.event_driven(
    input_mode="orders", backend="rust", profile="audit",
    accounting_backend="native_currency_v1",
).simulate(financial_request=audited_request, outcome_plan=plan)
actions = result.closed_outcomes()["closed_action"]
```

Full audit and actual requested package/account membership are mandatory, with
reporting-currency sweep. Algorithms, parent controls, concurrent/native-locus
packages, financial nodes, hedge/recovery and external command/report/decision
ingress require separate authority and refuse. Internally generated reports
can be consumed by the privileged empty-response restore driver.

Native physical completion and actor knowledge are separate gates. A physical
fill cannot manufacture receipt of its terminal report. A successful package
can later reach its declared deadline and stop scheduling normally; that stop
alone does not reopen financial obligations. Other unqualified terminal states
remain pending. The joined authority contributes to source identity.

| Actual native control on source and each installed target | Independent oracle |
|---|---|
|Buy1@100at5, buy1@100at8, sell2@110at20; feedback latency3|3 fills, fees4.2, cash1015.8, closed action net15.8|
|Same entry, sell2@90|3 fills, fees3.8, cash976.2, closed action net−23.8|
|Observe at21; sell report arrives23|Flat inventory/cash1015.8, action OPEN, closed count0, closed-action win rate unavailable|
|Observe at7 after first entry fill|Available798, reserved101, base1, fee1; action OPEN|
|Two packages/strategies on accounts7and8|6 fills, separate nets15.8and−23.8, fees8, total net−8, action win rate50%|

Native books are saved before report assertions. Cold readers check exact fill
side/lots/price, fee currency/count, economic/available/received times, cash
buckets and action completion. The execution-row supplement was frozen after
the first source book was captured; its cash/fee/outcome oracle already existed
before execution. Remaining14 public controls had that supplement beforehand.
Declared synthetic opportunities and FX are fixture assumptions, not observed
venue calibration or a general FX valuation certificate.

A distinct package lifetime additionally qualifies the existing financial
checkpoint composition. Entry3@120 splits1at10and2at12, with reports13and15.
At13 the first process checkpoints a pending client decision while the second
fill report remains undelivered. A fresh process refuses corrupt bytes and a
wrong caller codec on the same pristine target, then installs the valid packet
once. Pending views match before advancing. Empty responses allow the unvisited
exit3@125at30, received33. Cash2007.65, fees7.35 and action net7.65 reconcile.
Each lifetime has2 inherited fills and1 physical suffix fill; cumulative3 are
not added to inherited2 again. Final native facts retain the original
before-prefix request/action binding; historical financial work is not replayed.

Actual debit:16 public endpoint attempts,15 complete accepted returns,
18 physical account lifetimes and48 fills, plus one retained preflight refusal
with0 native instances. Three durable lifetimes use6 process instances and9
additional actual fills. Combined:21 native instances,24 physical account
instances,21 logical physical lifetimes and57 new fill executions. No completed
account is replayed. Closed-action evidence does not supply missing trade data.

2580 strict pure nodes pass on source and each exact installed target, including
35 new authority cases. Seven additional immutable request guards execute no
account. Architecture passes. Native14 is reused without compilation:
515 Rust inputs are byte-exact; existing992engine+166execution+47product+
6recorded+12safety receipts are inherited rather than rerun. The first739core
pair ran the finite financial/fresh-process controls. Final review found a V3
metadata gap: missing order_schema could take the generic no-order return.
The second pair adds the metadata guard; the final third pair also fixes
open cash/PnL availability. Its source and both installed targets pass2580pure and72negative original-book
views each.737production modules and all financial execution/native inputs are exact; the
18original books have exact schema1. SourceV5also withholds open-package net
until completion: the old partial-entry report mislabeled quote spend−101as
realized PnL. Six old open views per reader now report that metric unavailable,
with native cash and fees unchanged. The policy participates in source identity
to prevent stale result-cache reuse. Legacy partition branches are AST-exact
after only these declared V3policy changes. All original V4reports remain.
All closed-population monetary metrics match original controls; the open
realized-PnL field and versioned provenance change deliberately. This qualifies current artifacts
by explicit execution reuse and the new guard, without rerunning any account.
All three core producers/sdist rebuilds and first-pair publications are retained.
Execution-denied cold readers verify all new and earlier books. The result
records the complete original-path union and preserved historical gaps.

Core wheel/sdist-wheel SHA256:
`cf876e468a7536a1b727dc7dfe26fc6bcacf9ccb1e7de44c1012e3289a958483`.
Sdist: `1ea6e7401756715b0fcb7314a028f8c03d83a0db115b886dd257bb16f5d9a537`.
Native14: `daa0e0cac719ca0ab3cf303fc1fcc53f4929e07c47844e0b19f71fa441b75f2f`;
ELF: `9ad8854f0ef75777c5a255afb801c0a30346b970538dc20feb21d5d0d4ec7890`.
Private manifests seal exact source/artifact/installed membership.

Operational records retain the wrong-facade `fill_replay` refusal before owner
construction and the successful `event_driven` successor. A supervisor was
intentionally paused after a passing child to select a fresh create-only final
cold output directory. An initial absolute-path-only host lookup found nothing
and acted on nothing; verified relative-path lookup stopped only that supervisor.
Resumption skipped successful gates/accounts. No financial prefix was lost.
All historical missing Rust boundaries, old full-book/unit packet gaps, unknown
work and original numerical FAILs remain unchanged.

Two full inherited SHA reads and host PID/FD/maps review gate exact inactive27
scratch cleanup and superseded26 consumer retirement. Keep current27 sites,
06 dependency, artifacts, source/private data, originals/FAILs, offline cache
and protected history archive. Terminal receipts provide actual recovery and
the local commit. No CI/release/push/default promotion.

General shared-owner/strategy outcome allocation, arbitrary append and general
durable caller/retention restore, native margin/partial/async/FX/hedge and
independent strategy hedge/margin remain required. This qualifies named package
partial/async/restore compositions, not those general families. Python V4/V5
static linear-perpetual, frozen legacy, ordinary close-target portfolio,
opt-in Nautilus owned stop and declared OHLC/OLHC scopes remain. Whole requested
completion is false.

Final third-pair cold readers evaluate all18original books and72missing-authority
views per target. Prior inherited cold receipts reuse the AST-exact legacy
partition branch and unchanged execution/native modules. Current two core-only
consumers share exact native14; separate import/descriptor/origin checks run
without constructing an account. Cleanup retires obsolete core namespaces in
the shared provider while retaining its native members.
