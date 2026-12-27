"""APF must distinguish a stale intermediate mark from a missing final NAV."""

from dataclasses import replace

import pytest

import tests.test_mac_p13_evidence as account
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.normalization import normalize


@pytest.mark.parametrize("age_limit", [11, 12, 13])
@pytest.mark.parametrize("deposit", [False, True])
def test_mark_age_at_exact_capital_and_nav_cutoff(monkeypatch, age_limit, deposit):
    original = account._market

    def market(**kwargs):
        request = original(**kwargs)
        financial = request.financial
        bundle = financial.carry_bundle
        first, last = bundle.events
        assert first.economic_at == account.DAY - 12
        first = replace(first, payload=(0, age_limit))
        carry = replace(bundle, events=(first, last))
        return replace(request, financial=replace(financial, carry_bundle=carry))

    monkeypatch.setattr(account, "_market", market)
    spec, _, result = account._run(deposit=deposit, flow_at=account.DAY)
    assert result.nav == 1260 + 500 * deposit
    manifest = account._manifest(spec, result, deposit=deposit)
    if deposit and age_limit < 12:
        with pytest.raises(EvidenceError):
            account.account_evidence(result, spec=spec, manifest=manifest)
        return
    bundle = account.account_evidence(result, spec=spec, manifest=manifest)
    report = normalize(bundle, account._plan()).data
    _, first, last = report["rows"]
    metrics = report["metrics"]
    assert last["native_equity"] == result.nav
    assert metrics["physical_funds_growth"]["value"] == pytest.approx(
        result.nav / 1000 - 1
    )
    if age_limit < 12:
        assert first["native_equity"] is None
        assert last["simple_net_return"] is None
        assert metrics["total_return"]["status"] == "UNAVAILABLE"
        assert metrics["physical_funds_max_drawdown"]["value"] is None
    else:
        post = 1100 + 500 * deposit
        assert first["native_equity"] == post
        assert first["simple_net_return"] == pytest.approx(0.10)
        assert metrics["total_return"]["value"] == pytest.approx(
            1.10 * result.nav / post - 1
        )
