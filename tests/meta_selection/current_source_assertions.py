"""Keep current qualification separate from historical unchanged-finance gates."""
import pytest


def verify_convergence_source():
    from tools.q121_runtime.current_source import CURRENT_SOURCE_COMMIT, convergence_profile

    source = convergence_profile().verify()
    assert source["source_commit"] == CURRENT_SOURCE_COMMIT
    assert source["status"] == "PASS_EXACT_CURRENT_SOURCE_ONLY"
    assert not source["historical_financial_invariance_claim_reissued"]
    assert not source["native_artifacts_qualified"] and source["publication"] == "NOT_AUTHORIZED"
    return source


def current_source_rejects_historical_certificate(verify_historical, *, error=AssertionError):
    from tools import portfolio_repair_source_guard as guard

    source = verify_convergence_source()
    receipts = guard._historical_receipts(guard._qualification_manifest())
    assert receipts and all(row["claim_scope"] == "historical_only" for row in receipts.values())
    with pytest.raises(error):
        verify_historical()
    return source
