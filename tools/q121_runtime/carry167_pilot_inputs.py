"""Fixed public Carry inputs and bounded derived source custody, never finance."""
import json

from . import campaign164_store as store
from . import qualify as q

CASES = ("low-score", "mid-score", "high-score", "low-audit", "mid-audit", "high-audit",
         "late-audit", "continuous-audit")
SCHEMA = "quantbt.q121167.carry_pilot_inputs.v1"


def specification(name):
    if type(name) is not str or name not in CASES:
        raise ValueError("exact registered Carry pilot case required")
    points = {"low": (3, 0.), "mid": (30, 1.), "high": (60, 2.),
              "late": (30, 1.), "continuous": (30, 1.)}
    kind, retention = name.split("-")
    lookback, threshold = points[kind]
    return dict(case=name, params=dict(funding_lookback=lookback, entry_bps=threshold),
        retention=retention, scope="continuous" if kind == "continuous" else "is",
        fold=27 if kind == "late" else None if kind == "continuous" else 0,
        financial_invocations=1, optimizer_proposals=0)


def load_inputs(context):
    import numpy as np
    import pandas as pd
    from examples._q121_carry_inputs import CarryFacts
    manifest = json.loads((context.lane / "prepared.json").read_bytes())
    ref = manifest["input_blob"]
    if ref["raw_bytes"] > 32 * 1024**2 or ref["encoded_bytes"] > 16 * 1024**2:
        raise ValueError("bounded Carry derived input required")
    value = store.json_object(store.get_blob(context.lane / "inputs", ref, "request"))
    if (set(value) != {"schema", "spot", "perpetual", "funding", "source_identity", "index_ns", "ohlcv"}
            or value["schema"] != SCHEMA or not 0 < len(value["index_ns"]) <= 40000
            or len(value["ohlcv"]) != len(value["index_ns"])
            or any(type(t) is not int for t in value["index_ns"])):
        raise ValueError("exact Carry input schema/calendar census required")
    facts = CarryFacts(*(tuple(map(tuple, value[name])) for name in ("spot", "perpetual", "funding")),
        value["source_identity"])
    matrix = np.asarray(value["ohlcv"], dtype="float64")
    if matrix.shape != (len(value["index_ns"]), 5) or not np.isfinite(matrix).all():
        raise ValueError("full finite Carry OHLCV matrix required")
    frame = pd.DataFrame(matrix, index=pd.to_datetime(value["index_ns"], unit="ns", utc=True),
        columns=("open", "high", "low", "close", "volume"))
    return frame, facts, manifest


def payload(frame, facts, name):
    from examples.q121_public_carry import make_endpoint, make_provider
    from quantbt.financial_wfo import FinancialWfoWindowV1, stitch_financial_windows
    from quantbt.optimization.meta_selection.observer import market_signature
    from .wfo163_risk_probe import original_calendar
    spec = specification(name)
    endpoint = make_endpoint(make_provider(facts), meta_mode="off", trials=128)
    folds = original_calendar(frame.index)
    if (len(folds) != 28 or any(len(f.train_index) != 730 * 24 for f in folds)
            or folds[0].test_index[0].isoformat() != "2022-01-01T01:00:00+00:00"
            or folds[-1].test_index[-1].isoformat() != "2024-05-01T00:00:00+00:00"):
        raise ValueError("unchanged 28 monthly/730D calendar required")
    def window(index):
        return FinancialWfoWindowV1(route="event_driven", index=index,
            provider=endpoint.config.wfo_financial_provider, params=spec["params"],
            interval_ns=3_600_000_000_000, source_signature=market_signature(frame, index))
    value = (stitch_financial_windows([window(f.test_index) for f in folds], frame.index)
        if spec["scope"] == "continuous" else window(folds[spec["fold"]].train_index))
    return endpoint, value


def request_projection(request):
    from quantbt.core.financial_transport import financial_component
    from quantbt.metrics.financial_wfo import financial_wfo_request_identity
    request = financial_component(request)
    return dict(request_contract=financial_wfo_request_identity(request), retention=request.retention,
        opening_at_ns=request.observation_plan.opening_at, closing_at_ns=request.as_of,
        daily_endpoints=len(request.observation_plan.grid_times),
        carry_events=len(request.carry_bundle.events),
        opportunities=len(request.order_bundle.opportunities),
        decision_times=len(request.order_bundle.decision_times))


def prepare(context):
    from .wfo163_pilot import LANE
    from .wfo163_public_market import prepare as prepare_market
    frame, facts, market = prepare_market(LANE / "market-pack", LANE / "market-facts-review-v3.json",
        LANE / "market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
    value = dict(schema=SCHEMA, spot=facts.spot, perpetual=facts.perpetual, funding=facts.funding,
        source_identity=facts.source_identity, index_ns=frame.index.as_unit("ns").asi8.tolist(),
        ohlcv=frame.to_numpy().tolist())
    raw = store.json_bytes(value)
    if len(raw) > 32 * 1024**2:
        raise ValueError("Carry prepared source document raw cap")
    ref = store.BlobStore(context.lane / "inputs", max_store_bytes=16 * 1024**2).put(raw)
    requests = {}
    for name in CASES:
        _, window = payload(frame, facts, name)
        requests[name] = request_projection(window.prepare(specification(name)["retention"]).request)
        if requests[name]["daily_endpoints"] != (851 if name == "continuous-audit" else 730):
            raise ValueError("full registered window daily endpoint census differs")
    result = dict(schema=SCHEMA, status="PREPARED_NOT_FINANCE", input_blob=ref, requests=requests,
        market_identity=market.identity, custody_identity=market.custody_identity,
        source_identity=facts.source_identity, rows=len(frame), financial_invocations=0,
        output_admission="PROSPECTIVE_ESTIMATE_AND_FULL_BOUNDED_ACTUAL_CAPTURE_NOT_STATIC_BOUND")
    q.save(context.lane / "prepared.json", result)
    loaded, restored, manifest = load_inputs(context)
    if (not frame.equals(loaded) or restored != facts or manifest != result):
        raise ValueError("complete prepared source roundtrip differs")
    for name in CASES:
        _, window = payload(loaded, restored, name)
        if request_projection(window.prepare(specification(name)["retention"]).request) != requests[name]:
            raise ValueError("derived source request identity changed")
    q.save(context.lane / "input-roundtrip.json", dict(status="PASS_FULL_INPUT_AND_EIGHT_REQUEST_IDENTITIES",
        requests=len(requests), native_financial_invocations=0))
    return result
