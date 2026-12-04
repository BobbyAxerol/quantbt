"""Read a registered opportunity graph and its owner's retained outcome facts."""

from collections import defaultdict
from io import StringIO
from math import fsum, isclose

from quantbt.mode5.diagnostics.identity import canonical
from quantbt.mode5.dossier.records import Record

from .access import AccessPolicy
from .apf.errors import ResourceLimit
from .contracts import require_diagnostic_access
from .regime_catalog import require_regime_catalog_sources
from .regime_mechanism_evidence import _clock, _keys, _money, _text


SCHEMA = "quantbt.ri.opportunity_lifecycle.v1"
_ROOT = ("revision", "predecessor", "expires_ns", "environment", "policy", "regime", "target", "forecast")
_ORDER = ("order", "leg", "quantity", "replaces")
_FIELDS = {
    "GENESIS": _ROOT, "REOPEN": _ROOT, "REFRESH": ("revision",),
    "ARRIVAL": ("capacity", "prices", "quote_ns"), "ORDER": _ORDER, "UNWIND_ORDER": _ORDER,
    "CANCEL": ("order",), "FILL": ("order", "quantity"), "UNWIND_FILL": ("order", "quantity"),
    "TERMINAL": ("disposition",),
    "ECONOMICS": ("price_mtm", "fees", "recognized_carry", "net", "cash_settled", "obligations", "reference_net"),
}
_TERMINALS = {"NO_TRADE", "REJECTED", "NO_FILL", "PARTIAL", "COMPLETE", "FAILED", "UNWOUND", "RIGHT_CENSORED"}
_EVENT = ("id", "sequence", "root", "kind", "observed_ns", "available_ns", "source", "facts")
_DEFINITION = ("revision", "account", "profile", "currency", "price_basis", "risk_unit",
               "leg_units", "published_ns", "horizon_ns", "environment_ref", "policy_ref", "reference_ref")


def _quantities(row, legs, *, positive):
    _keys(row, legs)
    for value in row.values():
        _money(value)
        if value < 0 or (positive and value == 0):
            raise ValueError("invalid registered leg quantity")


def _events(source, witness, budget):
    _keys(source, ("schema", "definition", "events"))
    if source["schema"] != SCHEMA:
        raise ValueError("unsupported opportunity lifecycle schema")
    definition = source["definition"]
    _keys(definition, _DEFINITION)
    for name in set(_DEFINITION) - {"published_ns", "horizon_ns", "leg_units"}:
        _text(definition[name])
    if definition["environment_ref"] == definition["policy_ref"]:
        raise ValueError("environment and policy require separate eligibility authorities")
    legs = definition["leg_units"]
    if type(legs) is not dict or not legs:
        raise ValueError("registered leg units required")
    for name, unit in legs.items():
        _text(name)
        _text(unit)
    horizon = _clock(definition["horizon_ns"])
    if not _clock(definition["published_ns"]) <= witness.start_ns < horizon == witness.end_ns:
        raise ValueError("definition must precede the registered observation interval")
    rows = source["events"]
    if type(rows) is not list:
        raise ValueError("opportunity roster required")
    if len(rows) > budget.max_rows or len(legs) > budget.max_rows:
        raise ResourceLimit("opportunity lifecycle row budget exceeded")
    seen = {}
    sequences = set()
    for row in rows:
        _keys(row, _EVENT)
        for name in ("id", "root", "source"):
            _text(row[name])
        kind, facts = row["kind"], row["facts"]
        if type(kind) is not str or kind not in _FIELDS:
            raise ValueError("unsupported opportunity lifecycle fact")
        _keys(facts, _FIELDS[kind])
        observed, available = (_clock(row[name]) for name in ("observed_ns", "available_ns"))
        if not (witness.start_ns <= observed <= horizon and observed <= available <= witness.ready_ns):
            raise ValueError("fact outside the registered opportunity clocks")
        if row["id"] in seen:
            if seen[row["id"]] != row:
                raise ValueError("conflicting duplicate opportunity source event")
            continue
        sequence = _clock(row["sequence"])
        if sequence in sequences:
            raise ValueError("ambiguous opportunity producer sequence")
        sequences.add(sequence)
        seen[row["id"]] = row
    return definition, sorted(seen.values(), key=lambda row: (row["available_ns"], row["sequence"]))


def _root(row, roots, legs):
    facts = row["facts"]
    observed, available = row["observed_ns"], row["available_ns"]
    expires = _clock(facts["expires_ns"])
    predecessor = facts["predecessor"]
    if row["root"] in roots or not observed <= available < expires:
        raise ValueError("invalid genesis or registered expiry")
    if row["kind"] == "REOPEN":
        _text(predecessor)
        if predecessor not in roots or observed < roots[predecessor]["expires_ns"]:
            raise ValueError("reopen requires a distinct expired predecessor")
    elif predecessor is not None:
        raise ValueError("genesis cannot name a predecessor")
    _text(facts["revision"])
    _text(facts["regime"])
    if any(type(facts[key]) is not bool for key in ("environment", "policy")):
        raise ValueError("explicit eligibility declarations required")
    _quantities(facts["target"], legs, positive=True)
    if facts["forecast"] is not None:
        _money(facts["forecast"])
    return dict(facts, id=row["root"], genesis_ns=observed, available_ns=available, origin_source=row["source"],
                revisions={facts["revision"]: row}, arrival=[], orders={}, fills=[], terminal=None, economics=None)


def _order(root, row, legs, latest_fill_by_order):
    facts = row["facts"]
    order, leg, quantity = (facts[key] for key in ("order", "leg", "quantity"))
    _text(order)
    _text(leg)
    _money(quantity)
    unwind = row["kind"] == "UNWIND_ORDER"
    if (leg not in legs or quantity <= 0 or order in latest_fill_by_order
            or row["observed_ns"] < root["available_ns"]
            or (not unwind and row["observed_ns"] >= root["expires_ns"])):
        raise ValueError("invalid child order identity, quantity or clock")
    predecessor = facts["replaces"]
    if predecessor is not None:
        _text(predecessor)
        previous = root["orders"].get(predecessor)
        if (previous is None or previous["leg"] != leg or previous["unwind"] != unwind or previous["cancel"] is None
                or row["observed_ns"] < previous["cancel"]["observed_ns"]):
            raise ValueError("replacement requires a canceled same-root order on the same leg")
    latest_fill_by_order[order] = None
    root["orders"][order] = dict(facts, unwind=unwind, opened_ns=row["observed_ns"],
                                source=row["source"], filled=0.0, fill_ids=[], cancel=None)


def _apply(root, row, legs, latest_fill_by_order, horizon):
    kind, facts = row["kind"], row["facts"]
    observed, available = row["observed_ns"], row["available_ns"]
    if observed < root["genesis_ns"]:
        raise ValueError("event precedes its opportunity")
    if kind == "REFRESH":
        _text(facts["revision"])
        if facts["revision"] in root["revisions"] or available >= root["expires_ns"]:
            raise ValueError("invalid refresh revision or clock")
        root["revisions"][facts["revision"]] = row
    elif kind == "ARRIVAL":
        _quantities(facts["capacity"], legs, positive=False)
        _quantities(facts["prices"], legs, positive=True)
        if not (root["available_ns"] <= observed < root["expires_ns"]
                and _clock(facts["quote_ns"]) <= observed):
            raise ValueError("arrival outside the eligible window")
        root["arrival"].append(row)
    elif kind in {"ORDER", "UNWIND_ORDER"}:
        _order(root, row, legs, latest_fill_by_order)
    elif kind in {"CANCEL", "FILL", "UNWIND_FILL"}:
        order_id = facts["order"]
        _text(order_id)
        order = root["orders"].get(order_id)
        if order is None or observed < order["opened_ns"]:
            raise ValueError("event requires a valid prior same-root child order")
        cancel = order["cancel"]
        latest_fill = latest_fill_by_order[order_id]
        if kind == "CANCEL":
            if cancel is not None:
                raise ValueError("one distinct cancel per child order required")
            # A cancel can become available after a fill it contradicts.
            if latest_fill is not None and latest_fill >= observed:
                raise ValueError("cancel conflicts with a fill at or after its effective clock")
            order["cancel"] = row
        else:
            if cancel is not None and observed >= cancel["observed_ns"]:
                raise ValueError("fill at or after the effective cancel clock")
            quantity = facts["quantity"]
            _money(quantity)
            if order["unwind"] != (kind == "UNWIND_FILL"):
                raise ValueError("fill must preserve the child order's execution role")
            order["filled"] = fsum((order["filled"], quantity))
            if quantity <= 0 or (order["filled"] > order["quantity"]
                                 and not isclose(order["filled"], order["quantity"], rel_tol=1e-12)):
                raise ValueError("fill exceeds registered child quantity")
            if latest_fill is None or observed > latest_fill:
                latest_fill_by_order[order_id] = observed
            order["fill_ids"].append(row["id"])
            root["fills"].append(dict(row, leg=order["leg"]))
    elif kind == "TERMINAL":
        _text(facts["disposition"])
        if root["terminal"] is not None or facts["disposition"] not in _TERMINALS:
            raise ValueError("one declared terminal disposition required")
        root["terminal"] = row
    elif kind == "ECONOMICS":
        for name, value in facts.items():
            if name != "reference_net" or value is not None:
                _money(value)
        if root["economics"] is not None or observed != horizon:
            raise ValueError("one economic fact per origin at the common horizon required")
        root["economics"] = row


def _outcome(root, cutoff, horizon):
    terminal = root["terminal"]
    mature = cutoff >= root["expires_ns"] or terminal is not None
    disposition = terminal["facts"]["disposition"] if terminal else "MISSING" if mature else "PENDING"
    by_leg = defaultdict(list)
    for row in root["fills"]:
        by_leg[row["leg"]].append(row)
    completion = {}
    for leg, target in root["target"].items():
        fills = by_leg[leg]
        filled = fsum(row["facts"]["quantity"] for row in fills if row["kind"] == "FILL")
        deadline_filled = fsum(row["facts"]["quantity"] for row in fills
                               if row["kind"] == "FILL" and row["observed_ns"] < root["expires_ns"])
        unwind = fsum(row["facts"]["quantity"] for row in fills if row["kind"] == "UNWIND_FILL")
        completion[leg] = dict(requested=target, filled=filled, by_deadline=deadline_filled,
                               remaining=max(0.0, target - filled), unwound=unwind)
    if disposition == "COMPLETE":
        if any(not isclose(row["by_deadline"], row["requested"], rel_tol=1e-12)
               for row in completion.values()):
            raise ValueError("complete disposition requires the registered leg ratios by deadline")
        completed_at = terminal["observed_ns"]
        if completed_at < root["expires_ns"]:
            for leg, target in root["target"].items():
                filled_at_completion = fsum(
                    row["facts"]["quantity"] for row in by_leg[leg]
                    if row["kind"] == "FILL" and row["observed_ns"] <= completed_at
                )
                if not isclose(filled_at_completion, target, rel_tol=1e-12):
                    raise ValueError("complete disposition requires the registered leg ratios at its completion clock")
    if ((disposition == "NO_TRADE" and root["orders"])
            or (disposition in {"NO_FILL", "REJECTED"} and root["fills"])):
        raise ValueError("terminal disposition contradicts observed orders or fills")
    if root["economics"] is None:
        economics = dict(status="PENDING" if cutoff < horizon else "MISSING")
    else:
        facts = root["economics"]["facts"]
        accounted = fsum(facts[name] for name in ("price_mtm", "fees", "recognized_carry"))
        residual = fsum((facts["net"], -accounted))
        economics = dict(status="RECONCILED" if isclose(facts["net"], accounted, abs_tol=1e-10, rel_tol=0)
                         else "UNRECONCILED", residual=residual, source=root["economics"]["source"], **facts)
    return dict(root, orders=list(root["orders"].values()), revisions=list(root["revisions"].values()),
                maturity="MATURE" if mature else "PENDING", disposition=disposition,
                quantities=completion, economics=economics,
                bridge_status="UNALLOCATED_OR_MODELLED_DIFFERENCE", bridge_reason="NO_QUOTE_TO_CASH_DECOMPOSITION")


def _cohort(rows):
    complete = [row for row in rows if row["disposition"] == "COMPLETE"]
    mature = [row for row in rows if row["maturity"] == "MATURE"]
    scored = sum(row["disposition"] not in {"MISSING", "RIGHT_CENSORED"} for row in mature)
    reconciled = [row for row in rows if row["economics"]["status"] == "RECONCILED"]
    covered_complete = [row for row in complete if row["economics"]["status"] == "RECONCILED"]
    net = fsum(row["economics"]["net"] for row in reconciled) if rows and len(rows) == len(reconciled) else None
    refs = [row["economics"]["reference_net"] for row in reconciled]
    reference = fsum(refs) if net is not None and all(value is not None for value in refs) else None
    return dict(roots=[row["id"] for row in rows], mature=len(mature), scored=scored,
                ordered_origins=sum(any(not order["unwind"] for order in row["orders"]) for row in rows),
                filled_origins=sum(any(fill["kind"] == "FILL" for fill in row["fills"]) for row in rows),
                canceled_orders=sum(order["cancel"] is not None for row in rows for order in row["orders"]),
                outcomes={
        disposition: sum(row["disposition"] == disposition for row in rows)
        for disposition in sorted(_TERMINALS | {"PENDING", "MISSING"})
    }, scored_completion_rate=len(complete) / scored if scored else None,
        reconciled_origins=len(reconciled), all_origin_net=net, reference_net=reference,
        difference=fsum((net, -reference)) if reference is not None else None,
        complete_only_net=fsum(row["economics"]["net"] for row in covered_complete)
        if complete and len(complete) == len(covered_complete) else None)


def _view(events, definition, cutoff):
    roots, latest_fill_by_order = {}, {}
    for row in events:
        if row["available_ns"] > cutoff:
            break
        key = row["root"]
        if row["kind"] in {"GENESIS", "REOPEN"}:
            roots[key] = _root(row, roots, definition["leg_units"])
        elif key in roots:
            _apply(roots[key], row, definition["leg_units"], latest_fill_by_order, definition["horizon_ns"])
        else:
            raise ValueError("event has no causally registered opportunity")
    rows = [_outcome(root, cutoff, definition["horizon_ns"]) for root in roots.values()]
    environment = [row for row in rows if row["environment"]]
    policy = [row for row in rows if row["policy"]]
    return dict(cutoff_ns=cutoff, roots=rows, registered=_cohort(rows),
                environment=_cohort(environment), policy=_cohort(policy),
                eligibility={name: [row["id"] for row in rows if (row["environment"], row["policy"]) == pair]
                             for name, pair in (("intersection", (True, True)), ("environment_only", (True, False)),
                                                ("policy_only", (False, True)), ("neither", (False, False)))})


def _report_payload(metadata, events, cutoffs, max_bytes):
    with StringIO() as output:
        output.write("{")
        used = 2  # Include the closing brace in each admission check.
        for index, name in enumerate(sorted(metadata.keys() | cutoffs.keys())):
            header = ("," if index else "") + canonical(name) + ":"
            if name in cutoffs:
                section = canonical(_view(events, metadata["definition"], cutoffs[name]))
            else:
                section = canonical(metadata[name])
            section_bytes = len(section) if section.isascii() else len(section.encode("utf-8"))
            used += len(header) + section_bytes
            if used > max_bytes:
                raise ResourceLimit("opportunity lifecycle output byte budget exceeded")
            output.write(header)
            output.write(section)
            del section
        output.write("}")
        return output.getvalue()


def read_opportunity_lifecycle(*, catalog, evidence_ref, access, as_known_ns, budget):
    if not isinstance(access, AccessPolicy):
        raise TypeError("current AccessPolicy required")
    require_diagnostic_access(access)
    witness, = require_regime_catalog_sources(catalog, access, evidence_ref)
    if not witness.start_ns <= _clock(as_known_ns) <= access.cutoff_ns:
        raise ValueError("as-known cutoff outside the grant or prior to observation")
    sources = catalog.manifest.data["sources"]
    sizes = [source["bytes"] for source in sources]
    if max(sizes) > budget.max_artifact_bytes or sum(sizes) > budget.max_total_bytes:
        raise ResourceLimit("opportunity lifecycle byte budget exceeded")
    catalog.verify_current()
    definition, events = _events(catalog.require_ref(evidence_ref), witness, budget)
    metadata = dict(schema="quantbt.ri.opportunity_lifecycle_report.v1", role=witness.role,
                    definition=definition, source_ref=evidence_ref, source_witness_id=witness.identity)
    cutoffs = {"as_known": as_known_ns, "matured": access.cutoff_ns}
    payload = _report_payload(metadata, events, cutoffs, budget.max_total_bytes)
    return Record(payload)
