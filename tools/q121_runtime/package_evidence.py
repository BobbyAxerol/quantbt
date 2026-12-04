"""Retain small canonical public package traces, without private market data."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
LANE=ROOT/".maturin/q121-11/attempt-001"


def main():
    sys.path.insert(0,str(ROOT/"tests/packages_q12111"))
    import _quantbt_native as native
    from test_public_packages import triangle,run
    from test_public_hedge import hedge_request,scaled_request
    from test_public_atomic import atomic_request
    from test_joint_risk_atomic import joint_request
    from test_public_financial_packages import financed_round_trip,redemption_graph
    from test_risk_recovery import shock_request
    fixtures={"triangle3_fee":triangle(),"triangle3_leftover":triangle(partial=True),
        "hedge_partial_cancel_pending":replace(hedge_request(),as_of=23),
        "hedge_partial_cancel_effective":replace(hedge_request(),as_of=25),
        "hedge_100day_sparse":scaled_request(86_400_000_000_000),
        "firm_rfq_partial":atomic_request(),"joint_risk_accepted":joint_request(),
        "joint_risk_rejected":joint_request(asymmetric=True),
        "financed5leg":financed_round_trip(),"redemption4leg":redemption_graph(),
        "declared_risk_recovery":shock_request()}
    target=LANE/"domain-evidence-v5";target.mkdir(exist_ok=False)
    files={}
    for name,request in fixtures.items():
        result=run(request);packages=result.native.order_execution.packages
        value={"schema":"quantbt.q12111.public_packet.v1","classification":"SYNTHETIC_CONTRACT_CONFORMANCE_NOT_VENUE_CALIBRATION",
            "fixture":name,"as_of":request.as_of,"summary":result.summary(),
            "balance_keys":result.native.balance_keys.reshape(-1,2).tolist(),
            "balance_counts":result.native.balance_counts.reshape(-1,7).tolist(),
            "position_lots":result.native.position_lots.tolist(),
            "carry_trace":result.native.carry_trace.reshape(-1,9).tolist(),
            "packages":{"schema":packages.array_schema,"arrays":{spec[0]:getattr(packages,spec[0]).tolist() for spec in packages.array_schema if getattr(packages,spec[0]) is not None},
                "trace_kinds":packages.trace_kinds,"trace_reasons":packages.trace_reasons,
                "adverse_status":packages.adverse_status}}
        path=target/(name+".json")
        with path.open("x") as stream:
            json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write("\n")
        files[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    extensions=list(Path(native.__file__).parent.glob("*.so"))
    if len(extensions)!=1:raise ValueError("one candidate extension required")
    receipt={"schema":"quantbt.q12111.public_evidence.v1","files":files,
        "actual_account_invocations":len(fixtures),"native_extension":str(extensions[0]),
        "native_sha256":hashlib.sha256(extensions[0].read_bytes()).hexdigest(),
        "first_divergence":"NONE_ON_ASSERTED_PACKETS_SEE_PYTEST_ORACLES",
        "private_data":False,"new_downloads":False,"release":False}
    with (target/"manifest.json").open("x") as stream:
        json.dump(receipt,stream,sort_keys=True,indent=2,allow_nan=False);stream.write("\n")
    print(json.dumps({"actual_accounts":len(fixtures),"retained_files":len(files)}))


if __name__=="__main__":main()
