"""Public capability claims must match existing account guards; no execution."""
import ast
from copy import deepcopy
import hashlib
from pathlib import Path
import subprocess

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.linear_arbitrage_validation import validate_linear_arbitrage_spec
from quantbt.contracts._shared import ContractError
from quantbt.core import arbitrage as a

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ("BasisArbitrageSpec", "StatArbPairSpec", "CalendarSpreadSpec", "FundingArbitrageSpec", "IndexBasketArbSpec")


@pytest.fixture(autouse=True)
def financial_execution_forbidden(monkeypatch):
    import quantbt.backends.native_vectorized as vectorized
    import quantbt.core.vectorized as kernel
    def deny(*args, **kwargs):
        pytest.fail("capability contract tests must not execute an account or JIT")
    monkeypatch.setattr(vectorized, "_engine_units_v2", deny)
    monkeypatch.setattr(kernel, "_engine_units_v2", deny)


def spot_spec():
    return a.SpotPerpCashCarrySpec(
        arb_id="CAPABILITY_SPOT_PROFILE",
        legs=(a.ArbitrageLeg("SPOT", 1., role="spot", contract_type=a.ContractType.SPOT),
              a.ArbitrageLeg("PERP", -1., role="perp", funding_enabled=True)),
        hedge_policy=a.HedgePolicy(a.HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=a.SizingPolicy(a.SizingPolicyKind.TARGET_BASE_QTY, base_qty=1.),
    )


def linear_spec(*, borrow=0., yield_rate=0.):
    return a.FundingArbitrageSpec(
        arb_id="CAPABILITY_LINEAR_PROFILE",
        legs=(a.ArbitrageLeg("LONG", 1., funding_enabled=True), a.ArbitrageLeg("SHORT", -1.)),
        hedge_policy=a.HedgePolicy(a.HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=a.SizingPolicy(a.SizingPolicyKind.TARGET_BASE_QTY, base_qty=1.),
        carry_model=a.CarryModel(kind=a.CarryModelKind.FUNDING_AND_BORROW,
                                borrow_rate=borrow, cash_yield=yield_rate),
    )


def test_cashcarry_matrix_does_not_advertise_rejected_legacy_account():
    row = QuantBTEndpoint.arbitrage_support_matrix()["SpotPerpCashCarrySpec"]
    assert row["status"] == "schema_only"
    assert row["backends"] == "none" and row["route"] == "schema_only"
    assert "native_currency_v1" in row["requires"] and "FamilyExecutionSpec" in row["requires"]
    assert "ARBITRAGE_NATIVE_CURRENCY_REQUIRED" in row["limits"]
    assert "no implicit" in row["limits"]


def test_valid_spot_schema_stays_valid_and_existing_account_guard_stays_strict():
    value = spot_spec()
    assert value.legs[0].contract_type is a.ContractType.SPOT
    with pytest.raises(ContractError) as caught:
        validate_linear_arbitrage_spec(value)
    assert caught.value.code == "ARBITRAGE_NATIVE_CURRENCY_REQUIRED"
    assert caught.value.field == "spec.legs" and caught.value.details == {"symbols": ("SPOT",)}


@pytest.mark.parametrize("name", LEGACY)
def test_supported_legacy_rows_declare_their_actual_account_scope(name):
    row = QuantBTEndpoint.arbitrage_support_matrix()[name]
    assert row["status"] == "supported" and "native_vectorized" in row["backends"]
    assert row["account_profile"] == "legacy_linear_gross_cross"
    assert "linear" in row["limits"] and "zero borrow/yield" in row["limits"]
    if name in {"BasisArbitrageSpec", "StatArbPairSpec"}:
        assert "nautilus" in row["backends"].split(",")
        assert "Nautilus close-bar requires best_effort and unit multipliers" in row["limits"]


@pytest.mark.parametrize("field,kwargs", [("borrow_rate", {"borrow": .01}), ("cash_yield", {"yield_rate": .01})])
def test_borrow_or_yield_are_not_silently_supported_by_linear_rows(field, kwargs):
    with pytest.raises(ContractError) as caught:
        validate_linear_arbitrage_spec(linear_spec(**kwargs))
    assert caught.value.code == "ARBITRAGE_NATIVE_CURRENCY_REQUIRED"
    assert caught.value.field == "carry_model." + field


def test_zero_borrow_yield_linear_profile_remains_accepted():
    assert validate_linear_arbitrage_spec(linear_spec()) is None


def test_matrix_is_fresh_and_other_route_statuses_are_not_promoted():
    matrix = QuantBTEndpoint.arbitrage_support_matrix()
    before = deepcopy(matrix)
    matrix["SpotPerpCashCarrySpec"]["status"] = "supported"
    matrix["FundingArbitrageSpec"]["limits"] = "mutated"
    assert QuantBTEndpoint.arbitrage_support_matrix() == before
    assert before["FamilyExecutionSpec"]["status"] == "opt_in_local_source_candidate"
    assert before["CrossExchangeArbSpec"]["status"] == "schema_only"
    assert before["TriangularArbSpec"]["status"] == "schema_only"
    assert before["OptionsVolArbSpec"]["status"] == "specialized_route"


def _reviewed_endpoint_ast(commit, expected_sha256):
    source = subprocess.check_output(
        ["git", "show", f"{commit}:src/quantbt/endpoint.py"],
        cwd=ROOT,
    )
    assert hashlib.sha256(source).hexdigest() == expected_sha256
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "QuantBTEndpoint")
    seen = set()
    for node in cls.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("arbitrage", "arbitrage_support_matrix"):
            seen.add(node.name)
            if node.name == "arbitrage_support_matrix":
                node.body = [ast.Return(value=ast.Constant(value=None))]
            elif isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body = node.body[1:]
    assert seen == {"arbitrage", "arbitrage_support_matrix"}
    return ast.dump(tree, include_attributes=False)


def test_only_declared_metadata_and_factory_docstring_differ_from_baseline():
    # Compare the exact reviewed trees on this interpreter's AST representation.
    baseline = _reviewed_endpoint_ast(
        "39f5bee52b384e085b9161c5baecfc36a4374e49",
        "84a05be2ad7d3b338f7090bffbd53549793f839126b5c31340f27c6081cb9686",
    )
    reviewed = _reviewed_endpoint_ast(
        "ebefe696528b09d3738e667317d5ca7cd10c707f",
        "ba54a0e071048d3ff0505daacc3b1f4292d522c05381066cc97225934be39b4e",
    )
    assert baseline == reviewed


def test_metadata_only_introspection_does_not_construct_or_execute_backends():
    tree = ast.parse((ROOT / "src/quantbt/endpoint.py").read_bytes())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "QuantBTEndpoint")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "arbitrage_support_matrix")
    assert len([node for node in method.body if isinstance(node, ast.Return)]) == 1
    assert not any(isinstance(node, ast.Call) for node in ast.walk(method))
