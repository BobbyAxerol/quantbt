"""Two links back to the same settlement must survive archive round-trip."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from tests.q12116.test_product_order_expiry import expiry_request, _run
from tools.q121_runtime import carry167_packed_archive as packed


def _linked(operations, at):
    roots = [r for r in operations if r["parent_row"] is None]
    (expiry,) = [r for r in roots if r["kind"] == "PositionSettlement"]
    (release,) = [
        r for r in roots if r["kind"] == "Release" and r["available_at"] == at
    ]
    (revised,) = [r for r in roots if r["kind"] == "ModeledSettlementRevisionV3"]
    assert expiry["economic_at"] == 16 and expiry["available_at"] == at
    assert (revised["available_at"], revised["settlement_id"]) == (22, 2003)
    return expiry, release, revised


def _first_broken_link(rows, at):
    expiry, release, revised = _linked(rows, at)
    for row, key in [(release, "causation_id"), (revised, "settlement_operation_id")]:
        if row[key] != expiry["operation_id"]:
            return row["operation_id"], key
    return None


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("overpaid", [True, False])
def test_expiry_release_and_revision_have_one_origin(tmp_path, cross, late, overpaid):
    req, plan = expiry_request(35, cross=cross, late=late, overpaid=overpaid)
    out = _run(req, plan)
    root = tmp_path / "expiry"
    manifest = packed.write_output(
        root,
        SimpleNamespace(native=out.native, metadata={}, observation_history=None),
        binding={"case": "expiry"},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    assert manifest["complete_output"] is True
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        packed.read_output(root, manifest_sha256="0" * 64)
    saved = packed.read_output(
        root, manifest_sha256=manifest["manifest_sha256"]
    ).result.native
    rows = [
        r
        for pg in saved.financial_audit_page_v1["account.operations"]
        for r in pg["rows"]
    ]
    at = 16 + int(late)
    assert _first_broken_link(rows, at) is None
    assert saved.account_nav.tolist() == out.native.account_nav.tolist()
    _, _, revised = _linked(rows, at)
    assert revised["revised_remaining"] == (-3 if overpaid else 3)
    # Deliberately reattach each row to an existing, unrelated payment.
    (payment,) = [
        r
        for r in rows
        if r["kind"] == "SettleReceivable"
        and r["economic_at"] == 19
        and r["parent_row"] is None
    ]
    for index, key in [(1, "causation_id"), (2, "settlement_operation_id")]:
        copy = deepcopy(rows)
        target = _linked(copy, at)[index]
        target[key] = payment["operation_id"]
        assert _first_broken_link(copy, at) == (target["operation_id"], key)
        assert _first_broken_link(rows, at) is None
