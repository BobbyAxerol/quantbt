"""Retain tiny public product replay views, never calculate a second NAV."""
from dataclasses import replace
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.product_lifecycle import ProductBundle
from tests.products_q12106.test_public_product_runtime import event, fixing, profile, request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    rows = [event(0, "definition", profile=profile()), fixing(),
        event(2, "variation", (0, 0, 1001, 1), 10),
        event(3, "payment", (1002, 400), 11), event(4, "payment", (1002, 600), 12)]
    traces = []
    for cutoff, mark, expected in ((9, 110, 1010), (10, 110, 1010),
        (11, 110, 1010), (12, 110, 1010), (15, 105, 1005)):
        req = request(rows, as_of=cutoff, marks=(FinancialPrice(mark, 0, 0, maximum_age_ns=100),))
        result = endpoint.simulate(financial_request=req)
        assert result.nav == expected
        native = result.native
        traces.append({"cutoff": cutoff, "market_mark": mark, "expected_nav": expected,
            "summary": result.summary(),
            "balances": native.balance_counts.reshape(-1, 7).tolist(),
            "position_lots": native.position_lots.tolist(), "settlement_basis": native.position_basis.tolist(),
            "trace_metadata": native.product_trace_metadata.reshape(-1, 10).tolist(),
            "trace_basis": native.product_trace_basis.reshape(-1, 2).tolist()})
    output = {"schema": "quantbt.q12106.settlement_traces.v1", "status": "PASS",
        "route": "QuantBTEndpoint.fill_replay(native_currency_v1)",
        "scope": "Actual same-account supplied replay; independent goldens; no historical strategy or matching claim",
        "rows": traces}
    with args.out.open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": "PASS", "retained_snapshots": len(traces)}))


if __name__ == "__main__":
    main()
