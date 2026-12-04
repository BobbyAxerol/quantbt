"""Exact existing APF consumers over retained packets; never execute a strategy."""
from copy import deepcopy
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json

from . import qualify as q

GROUPS = {"calendar": ("calendar",), "shared": ("shared",),
          "funding": ("funding039", "funding040", "funding041")}


def bundle(record):
    from quantbt.diagnostics.apf.contracts import EvidenceBundle
    from quantbt.mode5.dossier.records import Record
    return EvidenceBundle(Record.of(record))


class Resolver:
    def __init__(self, bundles):
        self.bundles = {b.manifest.key: b for b in bundles}

    def manifests(self): return tuple(b.manifest for b in self.bundles.values())

    def resolve(self, key): return self.bundles[key]


def independent_ratios(result, originals):
    data = result.to_dict()
    if len(data["series"]) != len(originals): raise ValueError("all original series required")
    facts = []
    for series, source in zip(data["series"], originals, strict=True):
        points = source.record.data["tables"]["economic_path"]
        if source.record.data["tables"].get("cashflows") or source.manifest.record.data["economics"]["flow_contract"] != "ATTESTED_NONE":
            raise ValueError("independent ratio oracle requires explicit reconciled no-flow source")
        panel = series["panel"]
        rows = panel["rows"]
        if len(rows) != len(points): raise ValueError("complete original checkpoint roster required")
        for index, (point, row) in enumerate(zip(points, rows, strict=True)):
            if row["period_end_ns"] != point["time_ns"]: raise ValueError("checkpoint clock changed in consumer")
            if index == 0: continue
            previous = points[index - 1]
            valid = point["status"] == previous["status"] == "VALID"
            if not valid:
                if row["simple_net_return"] is not None:
                    raise ValueError("invalid checkpoint became a zero or valid return")
            elif previous["equity"] > 0:
                expected = float(Fraction(str(point["equity"])) / Fraction(str(previous["equity"])) - 1)
                if row["simple_net_return"] is None or abs(row["simple_net_return"] - expected) > 1e-12:
                    raise ValueError("independent supplied-NAV return differs")
        if all(p["status"] == "VALID" and p["equity"] > 0 for p in points):
            expected = float(Fraction(str(points[-1]["equity"])) / Fraction(str(points[0]["equity"])) - 1)
            actual = panel["metrics"]["total_return"]["value"]
            if actual is None or abs(actual - expected) > 1e-12:
                raise ValueError("whole no-flow growth differs")
        for field in ("closed_trade_profit_factor", "closed_action_win_rate"):
            if panel["metrics"][field]["value"] is not None:
                raise ValueError("trade/action metric fabricated without attribution")
        facts.append(dict(run_key=series["manifest"]["key"], status=panel["status"],
            qualified_intervals=panel["qualified_intervals"], metrics=panel["metrics"],
            checkpoint_count=len(points), source_currency=series["manifest"]["economics"]["native_currency"]))
    return facts


def revision_guards(original, plan):
    """Fault injections on actual source records, never edited original packets."""
    from quantbt.diagnostics.apf.service import QuantBTDiagnostics
    from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
    from quantbt.diagnostics.apf.errors import EvidenceError
    class MutableSource:
        current = original
        def catalog(self, **options):
            return InMemoryEvidenceSource((self.current,)).catalog(**options)
    source = MutableSource()
    service = QuantBTDiagnostics(source)
    runs = (original.manifest.key,)
    before = original.record.payload
    first = service.apf(runs=runs, plan=plan)
    first_snapshot = first.to_json()
    service.apf(runs=runs, plan=plan)
    hits = service.work["cache_hits"]
    future = deepcopy(original.record.data)
    future["manifest"]["clock"]["available_at_ns"] = plan.asof_ns + 1
    source.current = bundle(future)
    try:
        service.apf(runs=runs, plan=plan)
    except EvidenceError:
        pass
    else:
        raise ValueError("future revision bypassed warm-cache authorization")
    if service.work["cache_hits"] != hits: raise ValueError("unauthorized cache hit was consumed")
    stale = deepcopy(original.record.data)
    revisions = stale["manifest"]["source_revisions"]
    parent = next((r for r in revisions if r["kind"] == "carry"), None)
    dependent = next((r for r in revisions if parent is not None and not r["independent"]
        and any(d["source_id"] == parent["source_id"] for d in r["depends_on"])), None)
    if dependent is None: raise ValueError("actual carry-dependent valuation revision required")
    parent["revision"] = sha256((parent["revision"] + ":fault-injection").encode()).hexdigest()
    damaged = bundle(stale)
    invalid = QuantBTDiagnostics(InMemoryEvidenceSource((damaged,))).apf(runs=runs, plan=plan)
    panel = invalid.to_dict()["series"][0]["panel"]
    if panel["status"] == "SUPPORTED_RETURN" or panel["qualified_intervals"] != 0:
        raise ValueError("dependency revision mismatch did not invalidate canonical returns")
    if before != original.record.payload or first.to_json() != first_snapshot:
        raise ValueError("old source/result snapshot mutated during revision controls")
    return dict(future_revision_refused=True, cache_authorization_rechecked=True,
        dependency_invalidation_reasons=panel["reasons"], old_snapshot_unchanged=True,
        scope="FAULT_INJECTIONS_ON_RETAINED_RECORDS_NOT_OBSERVED_PROVIDER_RESTATEMENTS")


def request(name, originals, output, *, asof_ns):
    from quantbt.diagnostics.apf.contracts import APFPlan
    from quantbt.diagnostics.apf.service import QuantBTDiagnostics
    from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource, DirectoryEvidenceSource, ResolverEvidenceSource
    from quantbt.diagnostics.apf.exports import export_evidence
    from quantbt.diagnostics.apf.__main__ import main as cli
    currencies = {b.manifest.record.data["economics"]["native_currency"] for b in originals}
    if len(currencies) != 1: raise ValueError("one source-bound currency per request; no inferred peg")
    currency = currencies.pop()
    plan = APFPlan(asof_ns=asof_ns, reporting_currency=currency, risk_numeraire=currency,
                   calendar="UTC_24x7", frequency_ns=None, allowed_roles=("retrospective",))
    output.mkdir(parents=True, exist_ok=False)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(originals))
    runs = tuple(b.manifest.key for b in originals)
    result = service.apf(runs=runs, plan=plan)
    result.export(output / "frames-report", max_bytes=2 * 1024**2)
    q.save(output / "plan.json", asdict(plan))
    facts = independent_ratios(result, originals)
    repeated = service.apf(runs=runs, plan=plan)
    if repeated.identity != result.identity or service.work["cache_hits"] != len(originals):
        raise ValueError("actual repeated snapshot/cache identity differs")
    folders = tuple(export_evidence(b, output / ("archive-" + str(i)), max_bytes=2 * 1024**2)
                    for i, b in enumerate(originals))
    from_folder = QuantBTDiagnostics(DirectoryEvidenceSource(folders)).apf(runs=runs, plan=plan)
    resolved = QuantBTDiagnostics(ResolverEvidenceSource(Resolver(originals))).apf(runs=runs, plan=plan)
    if {result.identity, from_folder.identity, resolved.identity} != {result.identity}:
        raise ValueError("frame/folder/resolver canonical identities differ")
    argv = [word for folder in folders for word in ("--root", str(folder))]
    argv += ["--plan", str(output / "plan.json")]
    argv += [word for key in runs for word in ("--run", json.dumps(asdict(key)))]
    cli([*argv, "--output", str(output / "cli-report")])
    if (output / "cli-report/report.json").read_text() != result.to_json():
        raise ValueError("CLI and same-service notebook/frame result differ")
    tables = [result.page(asdict(key), limit=1000).data for key in runs]
    if any(t["rows"] != s["panel"]["rows"] or t["total_rows"] != len(t["rows"])
           for t, s in zip(tables, result.to_dict()["series"], strict=True)):
        raise ValueError("notebook table consumer did not use the same complete facts")
    q.save(output / "tables.json", dict(result_id=result.identity, tables=tables))
    guards = revision_guards(originals[0], plan)
    if service.work["financial_replays"] != 0: raise ValueError("APF consumer executed finance")
    dossier = dict(status="SOFTWARE_CHAIN_QUALIFIED_NO_ALLOCATION_ACTION", result_id=result.identity,
        request=name, facts=facts, transports=["frames", "folder", "resolver", "CLI", "same-service-notebook-table-pattern"],
        same_canonical_identity=True, revision_guards=guards, work=service.work,
        financial_invocations=0, independent_OOS=False, allocation_action="NONE",
        limits=["Short irregular intervals do not certify investment adequacy or paired contribution",
                "Funding correction clocks are modeled; separate arms are not provider restatements",
                "Calendar/shared currencies and nonoverlapping horizons are not combined",
                "Trade/action attribution unavailable; invalid intermediate events remain in source sidecars"])
    q.save(output / "decision.json", dossier)
    return dossier


def run(context):
    known = json.loads((context.lane / "seal.json").read_bytes())["known_at_ns"]
    capture = json.loads((context.lane / "inputs-capture.json").read_bytes())
    if capture != dict(input_sha256=q.digest(context.lane / "inputs.json"),
                       source_seal_sha256=q.digest(context.lane / "seal.json"), known_at_ns=known):
        raise ValueError("actual cold input custody differs; no automatic re-decode")
    inputs = json.loads((context.lane / "inputs.json").read_bytes())
    if set(inputs["sources"]) != set(n for names in GROUPS.values() for n in names):
        raise ValueError("all five exact retained sources required")
    results = {}
    for name, names in GROUPS.items():
        originals = tuple(bundle(inputs["sources"][key]["bundle"]) for key in names)
        results[name] = request(name, originals, context.lane / name, asof_ns=known)
        print("QUALIFIED_ACTUAL_U08_CONSUMER " + name, flush=True)
    value = dict(status="PASS_THREE_ACTUAL_U08_APF_CONSUMER_CHAINS", requests=results,
        sources=5, financial_invocations=0, installed_proof=False,
        observed_provider_revision_proof=False, phase_closed=False)
    q.save(context.lane / "result.json", value)
    return value
