# Native spot package outcomes from original fills and receipts

28 November 2026 UTC. [Admission](OWNED_SPOT_PACKAGE_ACTION_ADMISSION.md).
[General requirements](GENERAL_COMPLETION_REQUIREMENTS.md).

The native matcher completed four real spot fills for two sequential
packages. The prior action V3 report kept both disjoint actions open at
22 and 35. It applied the global carry backlog to both actions. At 35 the
only pending entries were two package deadline timers. The previous
before-execution plan also rejected shared physical account scopes.

The explicit `FinancialActionPlanV4` binds each action to one native
package before an audited Rust order execution. It joins original package
orders to original spot fill reports, cash and fee postings, and client
receipt membership. Each physical cash and fee change is attributed once.
Available and Reserved movements associated with an order hold have zero
economic effect. The initial physical reporting balance enters the
account-level baseline once. The outcome reports whole-action net PnL
only after its own inventory and order resources are discharged and its
receipts are observed.

| Observation horizon | Original native execution | Closed action reporting |
| --- | --- | --- |
| 17 | Both entry fills at 100 and package 91 exits at 110. Its receipt is due at 18. | Zero closed actions. Win rate unavailable. |
| 19 | Package 92 still holds its base units in an order reservation. Shared reporting cash is 1,817. | Package 91 closed at 18. Net +18 after fee 2, win rate 100%. |
| 22 | Package 92 also filled at 90, leaving shared cash 1,996 and no reserved base. Its last receipt is due at 24. | Package 91 closed. Package 92 PnL unavailable while its receipt remains pending. |
| 24 | The second terminal receipt is now in its original package membership. | Package 92 closed at 24. Net −22 after fee 2. Two actions, combined net −4, win rate 50%. |

The six fresh source and installed stream restores start from the 22
frontier. Each carries a complete 1 MiB caller payload and four inherited
fills. Each suffix records zero additional fills. The amount reconciles
to 1,996 in the shared account and 1,018 plus 978 in the disjoint accounts.

The partial control executes the second package exit in two fills at 90
and 104. The remaining unit keeps that action open at 22. At 26 both fills
exist and the last receipt remains pending. At 28 the action closes with
net −9 and fee 3. The cross-package inventory control has four native
fills and cash 1,998. It leaves the closed-action report unavailable during
that lifetime because one package sold base before acquiring its own.
Native matching still uses the actual physical account's buying power.

The source, directly built wheel and wheel rebuilt from sdist are tested
through the same endpoint. Artifact intake preserved a first manifest
failure that omitted three unchanged non-Python package members from the
qualifier. The successor verifies every source and package-data member and
installs the exact original artifacts.

This scope covers direct spot PnL and package receipt completion on native
account streams. FX settlement inside a shared package, funding, corrections,
capital flows, imported base inventory, general margin and strategy hedge
ownership remain OPEN. V2/V3 action plans keep their prior behavior.

The scoped software tests and local scratch cleanup are complete.

Each target passed 3,319 strict non-native regression nodes and 12 maintained
native regressions. Cold readback re-adapted 40 exact native books, including
four preserved reference books, 124 physical fills and 24 inherited fill
observations. The cold run constructed zero financial owners.

## Terminal custody and scratch cleanup

The terminal check removed 37,282,204 logical bytes in
3,506 inactive scratch files. It also retired
2 superseded core-only extractions,
covering 16,880,844 logical bytes in
1,520 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by -54,562,816 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 505,144 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `shared-package-actions-50/exit-custody.json` links the receipt.
