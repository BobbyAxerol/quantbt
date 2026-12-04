"""A121-21 supplied attribution, using synthetic ACCOUNT marks only.

Expected money is authored from the contract, never copied from reducer output.
These tests are intended for the lane's guarded, source-only SDK harness.
"""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
from decimal import Decimal, localcontext
from hashlib import sha256
import json
import pickle

import pytest

from quantbt.diagnostics.apf import APFAccountAttribution, EvidenceError
from tests.apf_q12113.fixtures import DAY, mark
from tests.apf_q12114.test_joint_replay import setup


SCHEMA = "quantbt.apf_account_attribution.v1"
CLOSING = ("20080", "20100", "19950", "20000", "20025")
NET = (("60", "15"), ("120", "-20"), ("-30", "-20"),
       ("1", "-1"), ("30", "-5"))
SLEEVES = ("private-sleeve-core", "private-sleeve-offset")
CAPITAL = ("private-capital-source/replaced-reserve", "private-capital-source/new-money")
RULE = "private-rule/path/net-monetary-v1"
REFS = ("d" * 64, "e" * 64, "f" * 64, "0" * 64, "9" * 64, "8" * 64)
CLONES = (deepcopy, lambda value: pickle.loads(pickle.dumps(value)))


def _money(actual, expected):
    assert type(actual) is str, "monetary output must remain a decimal string"
    assert Decimal(actual) == Decimal(expected)


def _fixture(*, fx=False, changes=None):
    def controlled_marks(i, manifest, tables):
        delta = (80, 100, -50, 0, 25)[i]
        for j, row in enumerate(tables["economic_path"]):
            row["equity"] = 20_000.0 + delta * j / 16
        if changes is not None:
            changes(i, manifest, tables)

    service, options = setup(draws=2, fx=fx, changes=controlled_marks)
    records = []
    for i, case in enumerate(options["replays"]):
        records.append(dict(
            schema=SCHEMA, run=asdict(case.run),
            manifest_digest=case.manifest_digest, request_digest=case.request_digest,
            start_ns=0, end_ns=16 * DAY, available_at_ns=16 * DAY,
            currency="USDT", rule_id=RULE, role="reconstructed_retrospective",
            source_refs=[REFS[0]], opening_equity="20000", closing_equity=CLOSING[i],
            external_flow="0", tolerance="0.000001",
            components=[dict(sleeve_id=sleeve, capital_source=capital,
                             net_pnl=net, source_refs=[ref])
                        for sleeve, capital, net, ref in
                        zip(SLEEVES, CAPITAL, NET[i], REFS[1:3])],
            fees=[dict(fee_id="private-fee-expense", currency="USDT", quantum="0.01",
                       count=11, source_ref=REFS[3],
                       allocations=[dict(sleeve_id=SLEEVES[0], count=6),
                                    dict(sleeve_id=SLEEVES[1], count=3)]),
                  dict(fee_id="private-fee-rebate", currency="USDT", quantum="0.01",
                       count=-7, source_ref=REFS[4],
                       allocations=[dict(sleeve_id=SLEEVES[0], count=-2),
                                    dict(sleeve_id=SLEEVES[1], count=-3)]),
                  dict(fee_id="private-fee-native", currency="BNB", quantum="0.0001",
                       count=13, source_ref=REFS[5],
                       allocations=[dict(sleeve_id=SLEEVES[0], count=4)])],
            resources=[dict(resource_id="private-resource-day1", time_ns=DAY,
                            available_at_ns=DAY, unit="USDT_reserved", account_total="100",
                            source_ref=REFS[3],
                            allocations=[dict(sleeve_id=SLEEVES[0], amount="60"),
                                         dict(sleeve_id=SLEEVES[1], amount="25")]),
                       dict(resource_id="private-resource-day2", time_ns=2 * DAY,
                            available_at_ns=2 * DAY, unit="USDT_reserved", account_total="40",
                            source_ref=REFS[4],
                            allocations=[dict(sleeve_id=SLEEVES[0], amount="10"),
                                         dict(sleeve_id=SLEEVES[1], amount="25")])]))
    return service, options, records


def _typed(records):
    return tuple(APFAccountAttribution.from_dict(row) for row in records)


def _compare(service, options, records):
    return service.compare_joint_replays(**options, attributions=_typed(records))


def _cases(result):
    section = result.record.data["joint_replay"]["attribution"]
    assert section["schema"] == "quantbt.apf_joint_attribution.v1"
    assert len(section["cases"]) == 5
    return section["cases"]


@pytest.mark.parametrize("role", ("supplied_execution_audit", "reconstructed_retrospective"))
def test_explicit_roles_are_supplied_provenance_not_execution_certification(role):
    service, options, records = _fixture()
    for row in records:
        row["role"] = role
    typed = _typed(records)
    assert typed[0].record.data["role"] == role
    result = service.compare_joint_replays(**options, attributions=typed)
    joint = result.record.data["joint_replay"]
    assert not joint["execution_verified"]
    assert not joint["automatic_execution"]
    assert not joint["score_or_capital_mutation"]
    assert service.work["financial_replays"] == 0


def test_literal_five_account_pnl_and_signed_residual_are_not_return_weights():
    service, options, records = _fixture()
    cases = _cases(_compare(service, options, records))
    for row, pnl, assigned, residual, status in zip(
        cases, ("80", "100", "-50", "0", "25"),
        ("75", "100", "-50", "0", "25"), ("5", "0", "0", "0", "0"),
        ("UNATTRIBUTED_RESIDUAL", "RECONCILED_WITHIN_TOLERANCE",
         "RECONCILED_WITHIN_TOLERANCE", "RECONCILED_WITHIN_TOLERANCE",
         "RECONCILED_WITHIN_TOLERANCE"),
    ):
        _money(row["account_pnl"], pnl)
        _money(row["assigned_net_pnl"], assigned)
        _money(row["unallocated_residual"], residual)
        assert row["status"] == status
    assert [c["net_pnl"] for c in cases[0]["components"]] == ["60", "15"]


@pytest.mark.parametrize("assigned,residual,status", (
    (None, "80", "UNATTRIBUTED_RESIDUAL"),
    ("81", "-1", "UNATTRIBUTED_RESIDUAL"),
    ("79.999999999999999999999999", "0.000000000000000000000001",
     "RECONCILED_WITHIN_TOLERANCE"),
    ("80.000000000000000000000001", "-0.000000000000000000000001",
     "RECONCILED_WITHIN_TOLERANCE"),
    ("79.999999", "0.000001", "RECONCILED_WITHIN_TOLERANCE"),
    ("79.999998999999999999999999", "0.000001000000000000000001",
     "UNATTRIBUTED_RESIDUAL"),
))
def test_missing_assignment_and_tiny_residual_are_never_clipped(assigned, residual, status):
    service, options, records = _fixture()
    first = records[0]
    first["fees"], first["resources"] = [], []
    first["components"] = [] if assigned is None else [
        dict(sleeve_id=SLEEVES[0], capital_source=CAPITAL[0], net_pnl=assigned,
             source_refs=[REFS[1]])]
    with localcontext() as context:
        context.prec = 6
        case = _cases(_compare(service, options, records))[0]
    _money(case["account_pnl"], "80")
    _money(case["assigned_net_pnl"], "0" if assigned is None else assigned)
    _money(case["unallocated_residual"], residual)
    assert case["status"] == status


def test_zero_pnl_with_no_components_does_not_claim_reconciliation():
    service, options, records = _fixture()
    records[3].update(components=[], fees=[], resources=[])
    case = _cases(_compare(service, options, records))[3]
    _money(case["account_pnl"], "0")
    _money(case["assigned_net_pnl"], "0")
    _money(case["unallocated_residual"], "0")
    assert case["components"] == []
    assert case["status"] == "UNATTRIBUTED_RESIDUAL"


def test_fees_retain_native_counts_rebates_and_unallocated_rows_without_second_pnl_charge():
    service, options, records = _fixture()
    result = _compare(service, options, records)
    case = _cases(result)[0]
    assert len(case["fees"]) == 3
    for fee, currency, quantum, count, assigned, unallocated, amount in zip(
        case["fees"], ("USDT", "USDT", "BNB"), ("0.01", "0.01", "0.0001"),
        (11, -7, 13), (9, -5, 4), (2, -2, 9), ("0.11", "-0.07", "0.0013"),
    ):
        assert fee["currency"] == currency
        _money(fee["quantum"], quantum)
        assert fee["count"] == count
        assert fee["allocated_count"] == assigned
        assert fee["unallocated_count"] == unallocated
        assert type(fee["unallocated_count"]) is int
        _money(fee["actual_native_amount"], amount)
    assert [fee["allocations"] for fee in case["fees"]] == [fee["allocations"] for fee in records[0]["fees"]]
    _money(case["account_pnl"], "80")
    _money(case["assigned_net_pnl"], "75")
    _money(case["unallocated_residual"], "5")
    for row in records:
        row["fees"] = []
    without_fees = _compare(service, options, records)
    for with_fee, without_fee in zip(_cases(result), _cases(without_fees)):
        for key in ("account_pnl", "assigned_net_pnl", "unallocated_residual", "components"):
            assert with_fee[key] == without_fee[key]
        assert without_fee["fees"] == []
        assert without_fee["fee_allocation_status"] == "NO_FEE_ROWS_SUPPLIED_NOT_PROOF_OF_ZERO"
    assert result.record.data["joint_replay"]["contrasts"] == without_fees.record.data["joint_replay"]["contrasts"]


def test_resource_observations_remain_nonadditive_support_not_netting_or_collateral_savings():
    service, options, records = _fixture()
    records[0]["resources"].append(dict(
        resource_id="private-resource-terminal-empty", time_ns=16 * DAY,
        available_at_ns=16 * DAY, unit="USDT_reserved", account_total="0",
        source_ref=REFS[5], allocations=[]))
    case = _cases(_compare(service, options, records))[0]
    assert len(case["resources"]) == 3
    assert [r["time_ns"] for r in case["resources"]] == [DAY, 2 * DAY, 16 * DAY]
    for resource, total, allocated, unallocated in zip(
        case["resources"], ("100", "40", "0"), ("85", "35", "0"), ("15", "5", "0"),
    ):
        _money(resource["account_total"], total)
        _money(resource["allocated_amount"], allocated)
        _money(resource["unallocated_amount"], unallocated)
    assert case["effects"]["netting"].startswith("UNAVAILABLE")
    assert case["effects"]["fee_savings"].startswith("UNAVAILABLE")
    assert case["effects"]["collateral"] == "OBSERVED_RESOURCE_ALLOCATION_NOT_BENEFIT"
    records[0]["resources"] = []
    no_support = _cases(_compare(service, options, records))[0]
    assert no_support["resources"] == []
    assert no_support["effects"]["collateral"].startswith("UNAVAILABLE")
    _money(no_support["unallocated_residual"], "5")


def test_resource_arithmetic_does_not_round_away_tiny_unallocated_support():
    service, options, records = _fixture()
    resource = records[0]["resources"][0]
    resource["account_total"] = "1000000000000000000000000.000000000000000000000002"
    resource["allocations"][0]["amount"] = "1000000000000000000000000"
    resource["allocations"][1]["amount"] = "0.000000000000000000000001"
    with localcontext() as context:
        context.prec = 6
        observed = _cases(_compare(service, options, records))[0]["resources"][0]
    _money(observed["allocated_amount"], "1000000000000000000000000.000000000000000000000001")
    _money(observed["unallocated_amount"], "0.000000000000000000000001")


@pytest.mark.parametrize("field,value", (
    ("schema", "quantbt.apf_account_attribution.v2"),
    ("role", "strict_OOS"), ("role", "retrospective"),
    ("currency", ""), ("rule_id", " "),
    ("manifest_digest", "not-a-sha"), ("request_digest", "A" * 64),
    ("source_refs", []), ("source_refs", ["not-a-sha"]),
    ("source_refs", [REFS[0], REFS[0]]),
    ("start_ns", True), ("end_ns", 16.0 * DAY),
    ("end_ns", 0), ("available_at_ns", 16 * DAY - 1),
    ("tolerance", "0"), ("tolerance", "-0.000001"),
    ("tolerance", "0.000001000000000000000001"),
    ("components", {}), ("fees", {}), ("resources", None),
))
def test_malformed_top_level_contract_is_not_normalized_or_promoted(field, value):
    _, _, records = _fixture()
    records[0][field] = value
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(records[0])


@pytest.mark.parametrize("value", (True, 1, 1.0, None, "NaN", "Infinity", "-Infinity",
                                   "1e32", "-1e32", "1e-25", "x", "0" * 97))
def test_money_requires_bounded_finite_decimal_strings(value):
    _, _, records = _fixture()
    records[0]["components"][0]["net_pnl"] = value
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(records[0])


@pytest.mark.parametrize("value", ("0.000000000000000000000001",
    "-0.000000000000000000000001", "99999999999999999999999999999999",
    "-99999999999999999999999999999999"))
def test_decimal_domain_boundaries_preserve_exact_input_under_small_ambient_context(value):
    _, _, records = _fixture()
    records[0]["components"][0]["net_pnl"] = value
    with localcontext() as context:
        context.prec = 6
        typed = APFAccountAttribution.from_dict(records[0])
    assert typed.record.data["components"][0]["net_pnl"] == value


@pytest.mark.parametrize("location", ("top", "component", "fee", "fee_allocation",
                                      "resource", "resource_allocation"))
@pytest.mark.parametrize("operation", ("missing", "extra_claim"))
def test_exact_fields_reject_missing_binding_and_extra_savings_claims(location, operation):
    _, _, records = _fixture()
    row = records[0]
    target, key = {
        "top": (row, "request_digest"),
        "component": (row["components"][0], "capital_source"),
        "fee": (row["fees"][0], "source_ref"),
        "fee_allocation": (row["fees"][0]["allocations"][0], "count"),
        "resource": (row["resources"][0], "unit"),
        "resource_allocation": (row["resources"][0]["allocations"][0], "amount"),
    }[location]
    if operation == "missing":
        target.pop(key)
    else:
        target["collateral_savings"] = "1"
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(row)


@pytest.mark.parametrize("change", ("duplicate_sleeve", "empty_capital", "missing_refs",
                                    "duplicate_refs", "invalid_ref"))
def test_components_need_explicit_unique_ownership_and_source_sha(change):
    _, _, records = _fixture()
    row = records[0]
    component = row["components"][0]
    if change == "duplicate_sleeve":
        row["components"].append(deepcopy(component))
    elif change == "empty_capital":
        component["capital_source"] = ""
    elif change == "missing_refs":
        component["source_refs"] = []
    elif change == "duplicate_refs":
        component["source_refs"] *= 2
    else:
        component["source_refs"] = ["bad-ref"]
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(row)


@pytest.mark.parametrize("change", ("quantum_mismatch", "quantum_zero", "quantum_negative",
    "duplicate_fee", "duplicate_allocation", "unknown_sleeve", "opposite_sign",
    "rebate_sign", "overallocated", "rebate_overallocated", "zero_fee_nonzero_allocation",
    "bad_sha", "bool_count", "float_count", "too_large_count", "too_small_count",
    "bool_allocation", "float_allocation", "too_large_allocation"))
def test_native_fee_quantum_identity_sign_and_exact_count_validation(change):
    _, _, records = _fixture()
    row = records[0]
    fee = row["fees"][0]
    allocation = fee["allocations"][0]
    if change == "quantum_mismatch":
        row["fees"][1]["quantum"] = "0.001"
    elif change == "quantum_zero":
        fee["quantum"] = "0"
    elif change == "quantum_negative":
        fee["quantum"] = "-0.01"
    elif change == "duplicate_fee":
        row["fees"].append(deepcopy(fee))
    elif change == "duplicate_allocation":
        fee["allocations"].append(deepcopy(allocation))
    elif change == "unknown_sleeve":
        allocation["sleeve_id"] = "unmapped"
    elif change == "opposite_sign":
        allocation["count"] = -1
    elif change == "rebate_sign":
        row["fees"][1]["allocations"][0]["count"] = 1
    elif change == "overallocated":
        allocation["count"] = 9
    elif change == "rebate_overallocated":
        row["fees"][1]["allocations"][0]["count"] = -5
    elif change == "zero_fee_nonzero_allocation":
        fee["count"] = 0
    elif change == "bad_sha":
        fee["source_ref"] = "private-source-path"
    elif change.endswith("allocation"):
        allocation["count"] = {"bool_allocation": True, "float_allocation": 1.0,
                               "too_large_allocation": 1 << 63}[change]
    else:
        fee["count"] = {"bool_count": True, "float_count": 1.0,
                        "too_large_count": 1 << 63, "too_small_count": -(1 << 63) - 1}[change]
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(row)


@pytest.mark.parametrize("count", (0, (1 << 63) - 1, -(1 << 63)))
def test_signed64_native_fee_boundaries_are_accepted_without_float_coercion(count):
    _, _, records = _fixture()
    records[0]["fees"][0].update(count=count, allocations=[])
    typed = APFAccountAttribution.from_dict(records[0])
    assert typed.record.data["fees"][0]["count"] == count
    assert type(typed.record.data["fees"][0]["count"]) is int


@pytest.mark.parametrize("change", ("duplicate_resource", "duplicate_allocation", "unknown_sleeve",
    "negative_total", "negative_allocation", "overallocated", "bad_sha", "before_window",
    "after_window", "available_before_observation", "available_after_record", "bool_clock"))
def test_observed_resource_allocations_do_not_exceed_support_or_knowledge(change):
    _, _, records = _fixture()
    row = records[0]
    resource = row["resources"][0]
    allocation = resource["allocations"][0]
    if change == "duplicate_resource":
        row["resources"].append(deepcopy(resource))
    elif change == "duplicate_allocation":
        resource["allocations"].append(deepcopy(allocation))
    elif change == "unknown_sleeve":
        allocation["sleeve_id"] = "unmapped"
    elif change == "negative_total":
        resource["account_total"] = "-1"
    elif change == "negative_allocation":
        allocation["amount"] = "-1"
    elif change == "overallocated":
        allocation["amount"] = "75.000000000000000000000001"
    elif change == "bad_sha":
        resource["source_ref"] = "not-sha256"
    elif change == "before_window":
        resource["time_ns"] = -1
    elif change == "after_window":
        resource["time_ns"] = 16 * DAY + 1
    elif change == "available_before_observation":
        resource["available_at_ns"] = DAY - 1
    elif change == "available_after_record":
        resource["available_at_ns"] = 16 * DAY + 1
    else:
        resource["time_ns"] = True
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(row)


@pytest.mark.parametrize("field,limit", (("components", 64), ("fees", 10000), ("resources", 10000)))
def test_oversized_row_collections_reject_instead_of_truncating(field, limit):
    _, _, records = _fixture()
    row = records[0]
    template = row[field][0]
    if field == "fees":
        template = dict(fee_id="f", currency="U", quantum="1", count=0,
                        source_ref=REFS[3], allocations=[])
    elif field == "resources":
        template = dict(resource_id="r", time_ns=0, available_at_ns=0, unit="u",
                        account_total="0", source_ref=REFS[3], allocations=[])
    id_field = {"components": "sleeve_id", "fees": "fee_id", "resources": "resource_id"}[field]
    row[field] = [dict(deepcopy(template), **{id_field: "bounded-" + str(i)})
                  for i in range(limit + 1)]
    assert len(json.dumps(row, separators=(",", ":")).encode()) < 2 * 1024**2
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(row)


def test_record_byte_budget_rejects_instead_of_clipping_metadata():
    _, _, records = _fixture()
    records[0]["rule_id"] = "x" * (2 * 1024**2)
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(records[0])


@pytest.mark.parametrize("field", ("fees", "resources"))
def test_oversized_allocation_rows_reject_instead_of_truncating(field):
    _, _, records = _fixture()
    row = records[0]
    row["components"] = [dict(deepcopy(row["components"][0]), sleeve_id="s" + str(i))
                         for i in range(64)]
    value = dict(count=0) if field == "fees" else dict(amount="0")
    row[field][0]["allocations"] = [dict(sleeve_id="s" + str(i), **value) for i in range(65)]
    with pytest.raises(EvidenceError):
        APFAccountAttribution.from_dict(row)


@pytest.mark.parametrize("change", ("run", "manifest", "request", "currency", "start", "end", "asof"))
def test_attribution_must_bind_exact_replay_window_currency_and_knowledge(change):
    service, options, records = _fixture()
    row = records[0]
    if change == "run":
        row["run"] = deepcopy(records[1]["run"])
    elif change == "manifest":
        row["manifest_digest"] = "7" * 64
    elif change == "request":
        row["request_digest"] = records[1]["request_digest"]
    elif change == "currency":
        row["currency"] = "USD"
    elif change == "start":
        row["start_ns"] = 1
    elif change == "end":
        row["end_ns"] -= 1
    else:
        row["available_at_ns"] += 1
    typed = _typed(records)
    with pytest.raises(EvidenceError):
        service.compare_joint_replays(**options, attributions=typed)


@pytest.mark.parametrize("change", ("missing", "extra", "reordered", "duplicate", "dict", "list"))
def test_nonempty_attributions_require_one_typed_record_per_ordered_replay(change):
    service, options, records = _fixture()
    typed = _typed(records)
    supplied = {"missing": typed[:-1], "extra": (*typed, typed[0]),
                "reordered": typed[::-1], "duplicate": (typed[1], *typed[1:]),
                "dict": tuple(records), "list": list(typed)}[change]
    with pytest.raises((EvidenceError, TypeError)):
        service.compare_joint_replays(**options, attributions=supplied)


@pytest.mark.parametrize("field,value", (("opening_equity", "20000.000002"),
                                        ("closing_equity", "20080.000002"),
                                        ("external_flow", "0.01")))
def test_full_account_boundaries_and_fixed_capital_cannot_be_overridden(field, value):
    service, options, records = _fixture()
    records[0][field] = value
    with pytest.raises(EvidenceError):
        _compare(service, options, records)


def test_boundaries_within_tolerance_are_accepted_without_rewriting_supplied_facts():
    service, options, records = _fixture()
    records[0]["opening_equity"] = "20000.0000005"
    records[0]["closing_equity"] = "20080.00000025"
    typed = _typed(records)
    payload = typed[0].record.payload
    result = service.compare_joint_replays(**options, attributions=typed)
    assert _cases(result)[0]["status"] == "UNATTRIBUTED_RESIDUAL"
    assert typed[0].record.payload == payload
    assert typed[0].record.data["opening_equity"] == "20000.0000005"
    assert typed[0].record.data["closing_equity"] == "20080.00000025"


def test_retrospective_information_is_accepted_only_after_its_actual_frontier():
    service, options, records = _fixture()
    for row in records:
        row["available_at_ns"] = 17 * DAY
    options["plan"] = replace(options["plan"], asof_ns=17 * DAY)
    result = _compare(service, options, records)
    _money(_cases(result)[0]["unallocated_residual"], "5")
    assert all(row["role"] == "reconstructed_retrospective" for row in records)


def test_reporting_currency_binding_uses_physical_marks_not_native_or_unit_nav():
    def flat_native_first_account(i, manifest, tables):
        if i == 0:
            for row in tables["economic_path"]:
                row["equity"] = 20_000.0

    service, options, records = _fixture(fx=True, changes=flat_native_first_account)
    # First account: literal 20000 USDT * .984 = 19680 USD, not unit NAV .984.
    for row, closing in zip(records, ("19680", "19778.4", "19630.8", "19680", "19704.6")):
        row.update(currency="USD", closing_equity=closing, components=[], fees=[], resources=[])
    case = _cases(_compare(service, options, records))[0]
    _money(case["account_pnl"], "-320")
    _money(case["unallocated_residual"], "-320")
    assert case["status"] == "UNATTRIBUTED_RESIDUAL"
    records[0]["closing_equity"] = "20000"
    with pytest.raises(EvidenceError):
        _compare(service, options, records)


def test_conflicting_same_time_physical_boundary_marks_block_attribution():
    def conflict(i, manifest, tables):
        if i == 0:
            tables["economic_path"].append(mark(16 * DAY, 20_081., sequence=3))

    service, options, records = _fixture(changes=conflict)
    try:
        result = _compare(service, options, records)
    except EvidenceError:
        return
    case = _cases(result)[0]
    assert case["status"].startswith("BLOCKED")
    assert case["account_pnl"] is None
    assert case["assigned_net_pnl"] is None
    assert case["unallocated_residual"] is None


def test_default_result_cache_scientific_statistics_and_source_stay_unchanged():
    service, options, records = _fixture()
    runs = tuple(case.run for case in options["replays"])
    source_before = tuple(bundle.record.payload for bundle in
                          service.source.catalog(asof_ns=16 * DAY).snapshot(runs))
    baseline = service.compare_joint_replays(**options)
    assert "attribution" not in baseline.record.data["joint_replay"]
    assert service.work["normalizations"] == 5
    assert service.work["cache_hits"] == 0
    cache_before = tuple((key, value.payload) for key, value in service._cache.items())
    explicit_empty = service.compare_joint_replays(**options, attributions=())
    assert explicit_empty.to_json() == baseline.to_json()
    assert explicit_empty.identity == baseline.identity
    assert service.work["cache_hits"] == 5
    attributed = _compare(service, options, records)
    assert attributed.identity != baseline.identity
    stripped = attributed.record.data
    stripped["joint_replay"].pop("attribution")
    assert stripped == baseline.record.data
    assert service.work["normalizations"] == 5
    assert service.work["cache_hits"] == 10
    assert tuple((key, value.payload) for key, value in service._cache.items()) == cache_before
    assert service.compare_joint_replays(**options).to_json() == baseline.to_json()
    assert service.work["cache_hits"] == 15
    assert service.work["financial_replays"] == 0
    assert tuple(bundle.record.payload for bundle in
                 service.source.catalog(asof_ns=16 * DAY).snapshot(runs)) == source_before


@pytest.mark.parametrize("clone", CLONES, ids=("deepcopy", "pickle"))
def test_typed_record_ownership_identity_and_from_dict_round_trip(clone):
    _, _, records = _fixture()
    original = deepcopy(records[0])
    typed = APFAccountAttribution.from_dict(records[0])
    payload, identity = typed.record.payload, typed.identity
    records[0]["components"][0]["net_pnl"] = "999"
    records[0]["fees"][0]["allocations"][0]["count"] = 0
    records[0]["source_refs"].clear()
    assert typed.record.data == original
    detached = typed.record.data
    detached["resources"][0]["allocations"][0]["amount"] = "0"
    restored = clone(typed)
    assert restored.identity == identity
    assert restored.record.payload == payload
    assert APFAccountAttribution.from_dict(restored.record.data).identity == identity
    with pytest.raises((FrozenInstanceError, AttributeError)):
        restored.record = typed.record
    changed = deepcopy(original)
    changed["rule_id"] += "/different"
    assert APFAccountAttribution.from_dict(changed).identity != identity


@pytest.mark.parametrize("clone", CLONES, ids=("deepcopy", "pickle"))
def test_detached_results_remain_immutable_and_identity_binds_attribution(clone):
    service, options, records = _fixture()
    original = deepcopy(records)
    typed = _typed(records)
    payloads = tuple(row.record.payload for row in typed)
    result = service.compare_joint_replays(**options, attributions=typed)
    assert records == original
    assert tuple(row.record.payload for row in typed) == payloads
    restored = clone(result)
    before = restored.to_json()
    exposed = restored.record.data
    exposed["joint_replay"]["attribution"]["cases"][0]["components"][0]["net_pnl"] = "999"
    assert restored.to_json() == before == result.to_json()
    assert restored.identity == result.identity
    records[0]["rule_id"] += "/new-provenance"
    changed = _compare(service, options, records)
    assert changed.identity != result.identity
    assert changed.record.data["series"] == result.record.data["series"]
    assert changed.record.data["joint_replay"]["contrasts"] == result.record.data["joint_replay"]["contrasts"]


def test_private_reporting_and_public_export_preserve_facts_without_raw_provenance(tmp_path):
    service, options, records = _fixture()
    result = _compare(service, options, records)
    private = result.to_json()
    public = result.to_json(public=True)
    private_section = json.loads(private)["joint_replay"]["attribution"]
    public_section = json.loads(public)["joint_replay"]["attribution"]
    assert private_section["schema"] == public_section["schema"]
    assert len(public_section["cases"]) == 5
    markdown = result.markdown()
    for secret in (*SLEEVES, *CAPITAL, RULE, *REFS,
                   "private-fee-expense", "private-fee-rebate", "private-fee-native",
                   "private-resource-day1", "private-resource-day2"):
        assert secret in private
        assert secret not in public
    assert SLEEVES[0] in markdown
    assert CAPITAL[0] in markdown
    assert "USDT_reserved" in markdown
    assert "BNB" in markdown and "0.0001" in markdown
    assert "UNATTRIBUTED_RESIDUAL" in markdown
    assert "UNAVAILABLE" in markdown
    assert [row["case_ordinal"] for row in public_section["cases"]] == [0, 1, 2, 3, 4]
    for row in public_section["cases"]:
        assert [component["sleeve_ordinal"] for component in row["components"]] == [0, 1]
    for record in records:
        for key in ("source_namespace", "producer_id", "run_id"):
            assert record["run"][key] not in json.dumps(public_section)
    forbidden = {"run", "case", "input_id", "manifest_digest", "request_digest", "rule_id",
                 "source_refs", "source_ref", "sleeve_id", "capital_source", "fee_id",
                 "resource_id", "path", "artifact_ref"}
    pending = [public_section]
    while pending:
        part = pending.pop()
        if isinstance(part, dict):
            assert forbidden.isdisjoint(part)
            pending.extend(part.values())
        elif isinstance(part, list):
            pending.extend(part)
    for row, pnl, assigned, residual in zip(
        public_section["cases"], ("80", "100", "-50", "0", "25"),
        ("75", "100", "-50", "0", "25"), ("5", "0", "0", "0", "0"),
    ):
        _money(row["account_pnl"], pnl)
        _money(row["assigned_net_pnl"], assigned)
        _money(row["unallocated_residual"], residual)
        assert [fee["currency_ordinal"] for fee in row["fees"]] == [0, 0, 1]
        for fee, count, allocated, unallocated, quantum in zip(
            row["fees"], (11, -7, 13), (9, -5, 4), (2, -2, 9),
            ("0.01", "0.01", "0.0001"),
        ):
            assert (fee["count"], fee["allocated_count"], fee["unallocated_count"]) == (
                count, allocated, unallocated)
            _money(fee["quantum"], quantum)
        assert [resource["resource_ordinal"] for resource in row["resources"]] == [0, 1]
        for resource, total, allocated, unallocated in zip(
            row["resources"], ("100", "40"), ("85", "35"), ("15", "5"),
        ):
            _money(resource["account_total"], total)
            _money(resource["allocated_amount"], allocated)
            _money(resource["unallocated_amount"], unallocated)
    private_root = tmp_path / "private"
    public_root = tmp_path / "public"
    result.export(private_root)
    result.export(public_root, public=True)
    assert (private_root / "report.json").read_text() == private
    assert (private_root / "report.md").read_text() == markdown
    assert (public_root / "report.json").read_text() == public
    assert not (public_root / "report.md").exists()
    for root in (private_root, public_root):
        marker = json.loads((root / "COMMITTED").read_text())
        for name, expected in marker.items():
            assert sha256((root / name).read_bytes()).hexdigest() == expected
    assert result.to_json() == private
    assert service.work["financial_replays"] == 0
