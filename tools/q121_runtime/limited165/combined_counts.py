"""Source-derived upper counts for the exact sealed G research requests.

This is cardinality algebra, not a matcher, event replay or account model.
Bounds include rejection/partial/cancel branches; no expected fill is assumed.
"""
from dataclasses import asdict
import hashlib
from pathlib import Path

from .combined_output import CombinedCounts
from .combined_requests import ROOT, qualify_input
from .wire_schema import need

_ENGINE = "rust/crates/quantbt-engine/src/"
SOURCE_PINS = {
    _ENGINE+"orders/algorithms_v1/execution.rs": "4c424dedd5581397251882fc174fde394bbf801b495c4d19b41cc9b7c9f028b2",
    _ENGINE+"orders/algorithms_v1/state.rs": "04e77e3977ced485d2adf40404e81ce1fc9ce4f4f1bce5f4b3c5bbe8277a23a8",
    _ENGINE+"account/carry/orders/algorithms.rs": "4a54f1cae297789a9509ac3e1663d75fdc3a3cb223a379f4427b7c0579b14bee",
    _ENGINE+"account/carry/orders/algorithm_reports.rs": "04ab3452e9262a796009f4d51e45697fe847e823161ac2ab12e49c6accf625c9",
    _ENGINE+"account/carry/orders/scheduling.rs": "e6ce48ec91106b9b967980f17ad15ce460545b31fa9443f07d85904dfa05d60b",
    _ENGINE+"account/carry/orders/fills.rs": "1f5c2d64c20c84a6f11303a79df190f66d2b3a7f984060db453ca64e815644af",
    _ENGINE+"account/carry/orders/matching.rs": "b57c78af15344fbb17995bc7b370b63130bf0acf1e98505b155d4c04c7dc8f9b",
    _ENGINE+"account/carry/orders/resources.rs": "1eb1c1468b15804e0513010e2e649cb1d0de8449701a64dd7e14df39fdae9f75",
    _ENGINE+"account/carry/orders/reports.rs": "91d4a0f2976ae6d2a584452d4748f842f167574192d5312141d9db8e46d9fe24",
    _ENGINE+"account/carry/observations.rs": "90837949a1d1ab687af5d2e43c28304570abf841d27e6c10f88b0b50560c979a",
    _ENGINE+"account/native_currency/observations.rs": "309ddbdc47b23a6d91341fe6e753eec057020b510f1b64de63b9f4fef73d87bb",
}


def verify_sources(root=ROOT):
    return tuple(name for name, sha in SOURCE_PINS.items()
                 if (Path(root)/name).is_symlink() or not (Path(root)/name).is_file()
                 or hashlib.sha256((Path(root)/name).read_bytes()).hexdigest() != sha)


def derive(request, *, case_id, root=ROOT):
    from .combined_literals import verify_sources as literal_sources
    need(not verify_sources(root) and not literal_sources(root), "count proof source changed")
    qualified = qualify_input(case_id, request)
    r, b = request.financial, request.financial.order_bundle
    task = b.algorithm_bundle.tasks[0]
    plans = () if b.package_bundle is None else b.package_bundle.plans
    # Exact identities exclude chase/amend/RNG/expiry, private callbacks, costs,
    # carry/flows and nested controllers. They cannot enter this algebra.
    need(all(not i.maker_fees and not i.taker_fees for i in b.instruments)
         and not b.recorded_reports and b.liquidity_bundle is None
         and r.carry_bundle is None and r.product_bundle is None and not r.operations,
         "unregistered count branch")
    opposite = lambda symbol: sum(p.symbol == symbol for p in b.opportunities)
    if case_id == "D01N":
        algorithm_places = algorithm_commands = task.maximum_actions
        periodic = 1  # Bracket: observation/report wakes, plus deadline only.
    else:
        policy = task.policy
        horizon = min(r.as_of, task.deadline_at-1)
        algorithm_places = min(task.maximum_actions,
            max(0, (horizon-task.starts_at)//policy.cadence_ns + 1))
        # next_release advances on every place even when it is rejected.
        # One visible child; each pending cancel is charged until terminal.
        algorithm_commands = min(task.maximum_actions, 2*algorithm_places)
        periodic = algorithm_places + 1
    by_symbol = {task.template.symbol: algorithm_places}
    package_places = package_commands = atomic_attempts = private_fills = 0
    for p in plans:
        need(p.recovery_policy == "abandon" and not p.risk_recovery, "retry/recovery count proof absent")
        atomic = p.policy in {"sim_account_atomic", "modeled_native_spread", "modeled_rfq"}
        if atomic:
            atomic_attempts += p.maximum_attempts
            for n in p.nodes:
                by_symbol[n.command.symbol] = by_symbol.get(n.command.symbol, 0) + p.maximum_attempts
            package_places += len(p.nodes)*p.maximum_attempts
            # Atomic workspace arrival calls install commands; discarded work
            # cannot add to final rosters or scheduled generated-event counts.
            package_commands += len(p.nodes)*p.maximum_attempts
            if p.policy != "sim_account_atomic":
                private_fills += len(p.nodes)*p.maximum_attempts
        else:
            for n in p.nodes:
                attempts = p.maximum_attempts if p.hedge and n.node_id == p.hedge.node_id else 1
                package_places += attempts
                by_symbol[n.command.symbol] = by_symbol.get(n.command.symbol, 0) + attempts
                # Live-order cancellation has no revision/price/risk reject
                # branch here; pending cancel dedup prevents repeated request.
                package_commands += 2*attempts
    orders = algorithm_places + package_places
    commands = algorithm_commands + package_commands + len(b.scheduled_commands)
    fills = sum(count*opposite(symbol) for symbol, count in by_symbol.items()) + private_fills
    # Submitted+accepted/rejected, pending+effective cancel; immediate terminal
    # adds at most one per place. No amendments/corrections or fee postings.
    reports = 2*commands + fills + orders
    operations = 2*commands + 3*fills
    postings = 4*commands + 6*fills
    algorithm_fills = algorithm_places*opposite(task.template.symbol)
    algorithm_reports = 2*algorithm_commands + algorithm_fills + algorithm_places
    observations = len(b.algorithm_bundle.observations)
    updates = 0 if not plans else len(b.package_bundle.hedge_updates)
    quotes = 0 if not plans else len(b.package_bundle.quotes)
    setup = 2 + len(plans)
    external = len(b.opportunities) + observations + quotes + updates + len(b.scheduled_commands)
    matches = sum(count*opposite(symbol) for symbol, count in by_symbol.items()) + len(b.opportunities)
    # Every report/operation has at most one delivery event. Reports can wake
    # the algorithm only when a new owned report changes its projection.
    nonwake = setup + external + commands + matches + reports + operations + 2*atomic_attempts + observations + updates
    algorithm_wakes = 1 + algorithm_reports + observations + periodic
    # refresh_packages excludes PackageWake itself; nonretry timer causes are
    # one deadline plus at most one review per bounded atomic attempt.
    package_wakes = (1 + commands + matches + reports + operations + 2*atomic_attempts
                     + 2*updates + 1 + atomic_attempts) if plans else 0
    dispatched = nonwake + algorithm_wakes + package_wakes
    snapshots = dispatched + len(r.observation_plan.grid_times) + 2
    traces = min(8*task.maximum_actions+32,
                 8*algorithm_commands+32 if case_id == "D01N" else
                 algorithm_commands + algorithm_reports + algorithm_places + 8)
    package_traces = 8*package_commands + 4*atomic_attempts + 32 if plans else 0
    counts = CombinedCounts(commands, orders, fills, reports, operations, postings, 1,
        traces, len(plans), package_traces, sum(len(p.nodes) for p in plans),
        atomic_attempts, len(r.currencies), len(b.instruments), len(r.instruments), snapshots)
    return dict(schema="quantbt.q121165.reachable_counts.v1", request_sha256=qualified["request_sha256"],
        kind="SOURCE_DERIVED_UPPER_NOT_MEASUREMENT", counts=asdict(counts),
        components=dict(algorithm_places=algorithm_places, algorithm_commands=algorithm_commands,
            package_places=package_places, package_commands=package_commands, atomic_attempts=atomic_attempts,
            algorithm_reports=algorithm_reports, external=external, matches=matches,
            nonwake=nonwake, algorithm_wakes=algorithm_wakes, package_wakes=package_wakes,
            dispatched=dispatched),
        observations_complete_by_count=snapshots <= r.observation_plan.maximum_snapshots,
        order_capacity_proved=orders <= b.profile.maximum_orders,
        per_order_report_capacity_proved=8+max(map(opposite, by_symbol), default=0) <= b.profile.maximum_reports_per_order,
        total_report_capacity_proved=reports+operations <= b.profile.maximum_orders*b.profile.maximum_reports_per_order)
