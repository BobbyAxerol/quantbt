# Actual-Fill Bracket Public Controls Admission

21 November 2026; baseline `9d74d39`. Previous goal turn made PROGRESS: source
and native qualification were committed (`ad8aca0`, `9d74d39`), not merely a
status update. Full16.7/P0-P3/16.8objectives remain intact. Continue the owner
[completion grant](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[contract](../../contracts/fill_anchored_bracket.md) and linked detailed guide.

## Exact Artifact And Information

Use the default0.4.4wheel with SHA256
`885cbbdf150d344d5b4e8dc75cf6b0cb1cfdff193dce726a799c95084ecd7ebd`.
Native custody is complete; fresh exact staging is mandatory. No rebuild,
download, optimizer, old study/account rerun or simulated venue claim.

Public route is `QuantBTEndpoint.event_driven(..., backend="rust",
accounting_backend="native_currency_v1").simulate(financial_request=...)`.
Synthetic explicit opportunities/observations with clocks0..100ns, no unknown
OHLC path, borrowing, funding or external flows. Spot controls have20,000QUOTE
and zero BASE, price/quantity/currency quantum1, BASE reporting FX100; source
maximum age1000ns. Native position-short controls use20,000cash, multiplier1,
mark100, explicit gross IM10%/MM0.5% and finite price bands. Not a venue rule or
economic alpha finding. Requested parent is10lots, long limit120/short limit80;
GTC, submit2, deadline90. Parent fills at3and4, not requested limit.

## Frozen Cases And Independent Expectations

|ID|Control|Literal expectation before any account|
|---|---|---|
|K01|Long first-fill,4at100then6at110|Activation4/anchor100; finalquota10, four2lotTPs/runner2; cash18,940/base10/NAV19,940|
|K02|Same fills, strict-full VWAP|Activation10/anchor106; same cash/quantity, different frozen levels|
|K03|Terminal-with-fill,7at100then cancel remainder|Anchor100/quota7/four1lotTPs/runner3; cash19,300/base7/NAV20,000|
|K04|Same partial parent, strict-full|No activation/resolved levels; partial inventory remains visible, not falsely called protected|
|K05|K01then TP1two1lotfills at110, stop8at90|Ordered entry/exit lots conserved; flat/cash19,880, no fees|
|K06|K05with explicit minimum fee1count/fill|Five fills/fee5; flat/cash19,875; fee profile is modeled, not default0.0004|
|K07|Actual first fill105, later110|Anchor105, not requested120; cash18,920/base10/NAV19,920|
|K08|K01with later fill120|Earlier commands/fill prefix and frozen anchor100 unchanged; final price-lots sum1,120/cash18,880/base10/NAV19,880|
|K09|Full VWAP106/gridmultiple5; stopfraction1/10, TPdistances2/4/6/8gridticks|Stop95, TP115/125/135/145, rounding once; same finances asK02|
|K10|Absolute legacy bracket matched toK05|Same actual fills/cash; no new sidecar in the official old-policy task summary|
|K11|Short first-fill,4at100then6at90|Activation4/anchor100, quota10/runner2; position-10, mark100/NAV19,940|
|K12|Same short, strict-full|Activation10/anchor94, same position/NAV; adverse/profit directions mirrored|

Unless stated otherwise levels are distance10/20/30/40gridticks for TP and
distance10for stop, independent one-fifth quantities, floor rounding, last-price
trigger and fill-caused OCO. Cases without trigger observations keep open
inventory, not forced liquidation. Terminal cases cancel explicitly; no hidden
expiry or market escalation. Pure builders/oracles must prove lot/clock/fee/unit
feasibility and expected traces before runtime. Do not mutate recipes after
outcomes to obtain a PASS; genuine fixture defects require separate sealed
successor/evidence/debit within the continuing completion grant.

Anchor choice is locked explicitly: K01/K05/K06/K07/K08/K11 use `first_fill`;
K02/K03/K04/K09/K12 use `activation_vwap`; K10 remains legacy absolute. Preserve
raw exact sums/denominators: full long1,060/10, terminal700/7 and short940/10,
not silently reduced output ratios. Earlier native unit witnesses separately
cover first-activation VWAP and late earlier-economic details.

Prospective K09 strengthening before any source/runtime test: stop uses a
one-tenth fraction, retaining expected95. Incorrectly pre-rounding the VWAP to
105 would produce90 on this grid, so the case now distinguishes that defect;
integer grid distances alone would not. TP distances and finances are unchanged.

## Output And Gates

Disjoint source workers, no guarded test while any writer is live. Preserve
genuine document preimages first. Pure/negative/architecture gates precede
fresh exact wheel staging, core/native origin and capability checks, zero-account
constructor/request preflights. Then at most12once-only physical accounts, one
case per guarded command. Debit/input/source identity saved before execution;
capture actual native return before public adaptation/assertions. Save all old
native arrays/getters plus the explicit new callable contingent-state sidecar;
do not omit it because an old reflection codec skips callables. Save complete
public summary/report and exception prefix before comparison. Re-read cold;
join actual report IDs/prices/lots, anchor/grid/quota, balances/positions/NAV,
fees and official explanation. Output/financial validity/expectation mismatches
are separate statuses. A stop trigger is not a fill; original entry completion
does not imply action/campaign closure.

Keep existing hard caps:256native arrays,256KiBheader,4MiBnumeric/packet,
256KiBfinancial JSON and2MiBpublic JSON. Preparation uses a prospective bounded
fixture forecast plus actual complete-output checks, not a claimed static proof
of arbitrary native/Python errors. No truncation or cap lifting; overflow is
retained failure and stops further accounts. Incomplete output/error is not a
valid financial outcome. No account retry on observation timeout or adapter
failure; diagnose retained packets and continue only genuinely unused slots.

## Budget And Exit

Hard stop21November19:00UTC. One financial worker/numeric thread, RSS2GiBruntime/
512MiBsource,120seconds/account,180other commands.2,400failure-inclusive command
seconds including120metadata/360custody; inherited measured controller1,800s.
Scratch128MiB, retained128MiB plus16MiBpublication, diskreserve5GiB plus entire
272MiBremaining peak, RAMavailable512MiB/inodes10,000. All attempts remain
cumulative. No Rust compile/build/network/optimizer/JIT/CI/release/default change.

Retain all inputs/full outputs/errors/debits/logs/oldFAILs/source/wheel/data/
environments/offline dependencies. Two host PID/FD/maps checks, two inherited
hash passes and exact ignored/inactive scratch cleanup before local commit.
No broader P0-P3/venue/action/performance/16.8closure is inferred from this pack.
