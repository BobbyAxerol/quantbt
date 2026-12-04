"""Literal reporting witnesses only; no execution or producer certification."""

from dataclasses import FrozenInstanceError, asdict, replace
import hashlib
import json

import pytest

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.action_lifecycle import ActionCompletionV1, ActionRosterV2
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import ActionRoster, LedgerObservations, RecordedOutcome


def _contract(**changes):
    values = dict(scope="full", unit="closed_action", currency="USDT",
        baseline_equity=100., baseline_time_ns=0, scope_end_ns=30,
        sampling="observed_bar", annual_periods=365.25, equity_clock="recorded_event",
        matching="position_episode", grouping="authoritative_action_id",
        ledger_scope="closed_in_scope_lifetime")
    values.update(changes)
    return ReportingContractV1(**values)


def _completion(**changes):
    values = dict(action_id="A", source_identity="literal-source",
        request_identity="literal-request", result_identity="literal-result",
        observed_at_ns=30, available_at_ns=30, membership_complete=True, status="open")
    values.update(changes)
    return ActionCompletionV1(**values)


def _closed(**changes):
    values = dict(status="closed", terminal_at_ns=25, terminal_sequence=7,
        completion_witness="recorded settlement completion")
    values.update(changes)
    return _completion(**values)


def _legs():
    return (
        RecordedOutcome(trade_id="A-long", action_id="A", symbol="BTC", side="long",
            currency="USDT", opened_at_ns=0, closed_at_ns=10, close_sequence=1,
            gross_pnl=120., allocated_fee=5., allocated_funding_cost=-2.,
            allocated_slippage_cost=3.),
        RecordedOutcome(trade_id="A-short", action_id="A", symbol="ETH", side="short",
            currency="USDT", opened_at_ns=0, closed_at_ns=12, close_sequence=2,
            net_pnl=-80., allocated_fee=0., allocated_funding_cost=0.,
            allocated_slippage_cost=0.),
    )


def _roster(completion, **changes):
    values = dict(action_id="A", outcome_ids=("A-long", "A-short"),
        shared_net_adjustment=-5., allocation_witness="shared cost not allocated to legs",
        completion=completion)
    values.update(changes)
    return ActionRosterV2(**values)


def _observations(records, rosters, *, cutoff=30, result_identity="literal-result"):
    return LedgerObservations(records=records, rosters=rosters, matching="position_episode",
        coverage=ReportingCoverageV1(result_identity=result_identity, producer="literal-source",
            profile="audit", ledger="complete", retained_rows=len(records), dropped_rows=0),
        valuation_time_ns=cutoff)


def _value(report, name, expected):
    metric = report.metric("closed_action." + name)
    assert metric.status == "valid"
    assert metric.value == expected


def _unavailable(report):
    for name in ("closed_count", "win_count", "loss_count", "win_rate", "net_pnl", "expected_payoff"):
        metric = report.metric("closed_action." + name)
        assert metric.status == "unavailable"
        assert metric.value is None
        assert metric.reason


@pytest.mark.parametrize("pending", [(), ("order:17",), ("debt:18",), ("claim:19",)])
def test_complete_open_authority_keeps_flat_members_open(pending):
    obs = _observations(_legs(), (_roster(_completion(pending_obligation_ids=pending)),))
    report = reduce_ledger(obs, _contract(), retain_population=True)
    for name, expected in (("closed_count", 0), ("win_count", 0), ("loss_count", 0),
            ("net_pnl", 0), ("open_at_observation_end_count", 1), ("open_realized_net_pnl", 32)):
        _value(report, name, expected)
    assert report.metric("closed_action.win_rate").value is None
    metadata = json.loads(report.provenance_json)
    assert metadata["closed_population_ids"] == []
    assert metadata["open_shared_net_adjustment"] == -5
    assert metadata["shared_net_adjustment"] == 0


@pytest.mark.parametrize("authoritative_net", [None, 117.])
def test_closed_signed_funding_and_shared_cost_are_counted_once(authoritative_net):
    first, second = _legs()
    records = (replace(first, net_pnl=authoritative_net), second)
    obs = _observations(records, (_roster(_closed()),))
    before = obs.identity
    report = reduce_ledger(obs, _contract(), retain_population=True)
    for name, expected in (("closed_count", 1), ("win_count", 1), ("loss_count", 0),
            ("net_pnl", 32), ("expected_payoff", 32), ("allocated_fee", 5),
            ("allocated_funding_cost", -2), ("allocated_slippage_cost", 3),
            ("open_at_observation_end_count", 0), ("open_realized_net_pnl", 0)):
        _value(report, name, expected)
    metadata = json.loads(report.provenance_json)
    assert metadata["closed_population_ids"] == [["A-long", "A-short"]]
    assert metadata["leg_net_sum"] == 37
    assert metadata["shared_net_adjustment"] == -5
    assert metadata["population_net_sum"] == 32
    assert obs.identity == before
    assert obs.records == records
    json.dumps(report.to_metadata(), allow_nan=False)


def test_unsealed_membership_invalidates_entire_closed_action_population():
    good = RecordedOutcome(trade_id="B-leg", action_id="B", symbol="BTC", side="long",
        currency="USDT", closed_at_ns=15, close_sequence=3, net_pnl=9.)
    rosters = (_roster(_completion(membership_complete=False)),
        _roster(_closed(action_id="B"), action_id="B", outcome_ids=("B-leg",), shared_net_adjustment=0.))
    obs = _observations(_legs() + (good,), rosters)
    _unavailable(reduce_ledger(obs, _contract()))
    trades = reduce_ledger(obs, _contract(unit="closed_trade", grouping="none"))
    assert trades.metric("closed_trade.closed_count").value == 3
    assert trades.metric("closed_trade.net_pnl").value == 46


@pytest.mark.parametrize("start,end,scope,count", [
    (0, 20, "full", 0), (15, 30, "scoped", 1),
    (25, 30, "scoped", 1), (0, 25, "full", 1), (26, 30, "scoped", 0),
])
def test_action_scope_uses_settlement_boundary_not_last_leg(start, end, scope, count):
    obs = _observations(_legs(), (_roster(_closed()),))
    report = reduce_ledger(obs, _contract(baseline_time_ns=start, scope_end_ns=end, scope=scope))
    _value(report, "closed_count", count)
    _value(report, "net_pnl", 32 if count else 0)


@pytest.mark.parametrize("reverse_input", [False, True])
def test_action_order_uses_terminal_timestamp_then_terminal_sequence(reverse_input):
    records = tuple(RecordedOutcome(trade_id=name, action_id=name, symbol="BTC", side="long",
        currency="USDT", closed_at_ns=close, close_sequence=sequence, net_pnl=pnl)
        for name, close, sequence, pnl in (("slow", 5, 1, 10.), ("loss", 15, 2, -4.), ("fast", 16, 3, 3.)))
    rosters = tuple(_roster(_closed(action_id=name, terminal_at_ns=terminal, terminal_sequence=sequence),
        action_id=name, outcome_ids=(name,), shared_net_adjustment=0.)
        for name, terminal, sequence in (("slow", 25, 20), ("loss", 20, 99), ("fast", 25, 10)))
    if reverse_input:
        records, rosters = records[::-1], rosters[::-1]
    report = reduce_ledger(_observations(records, rosters), _contract(), retain_population=True)
    assert json.loads(report.provenance_json)["closed_population_ids"] == [["loss"], ["fast"], ["slow"]]
    _value(report, "max_win_streak", 2)
    _value(report, "max_loss_streak", 1)
    _value(report, "net_pnl", 9)


def test_duplicate_action_completion_boundary_is_unavailable():
    records = tuple(RecordedOutcome(trade_id=name, action_id=name, symbol="BTC", side="long",
        currency="USDT", closed_at_ns=10, close_sequence=sequence, net_pnl=5.)
        for name, sequence in (("A", 1), ("B", 2)))
    rosters = tuple(_roster(_closed(action_id=name), action_id=name, outcome_ids=(name,),
        shared_net_adjustment=0.) for name in ("A", "B"))
    _unavailable(reduce_ledger(_observations(records, rosters), _contract()))


def test_mixed_open_v2_and_closed_legacy_actions_do_not_leak_population_or_costs():
    closed = RecordedOutcome(trade_id="B-leg", action_id="B", symbol="BTC", side="long",
        currency="USDT", closed_at_ns=18, close_sequence=3, net_pnl=-20.)
    rosters = (_roster(_completion(pending_obligation_ids=("debt",))),
        ActionRoster(action_id="B", outcome_ids=("B-leg",), shared_net_adjustment=-3.,
            allocation_witness="unallocated shared charge"))
    report = reduce_ledger(_observations(_legs() + (closed,), rosters), _contract(), retain_population=True)
    for name, expected in (("closed_count", 1), ("win_count", 0), ("loss_count", 1),
            ("net_pnl", -23), ("open_at_observation_end_count", 1), ("open_realized_net_pnl", 32)):
        _value(report, name, expected)
    metadata = json.loads(report.provenance_json)
    assert metadata["closed_population_ids"] == [["B-leg"]]
    assert metadata["shared_net_adjustment"] == -3
    assert metadata["open_shared_net_adjustment"] == -5


@pytest.mark.parametrize("open_member", [False, True])
@pytest.mark.parametrize("valuation", [None, 0., 7.])
def test_v2_unrealized_requires_whole_action_witness_and_replaces_leg_marks(open_member, valuation):
    first, second = _legs()
    second = replace(second, closed_at_ns=None if open_member else 12, open_unrealized_pnl=999.)
    completion = _completion(open_unrealized_pnl=valuation,
        valuation_witness=None if valuation is None else "whole-action valuation including debt")
    report = reduce_ledger(_observations((first, second), (_roster(completion),)), _contract())
    metric = report.metric("closed_action.open_unrealized_pnl")
    if valuation is None:
        assert metric.status == "unavailable" and metric.value is None and metric.reason
    else:
        _value(report, "open_unrealized_pnl", valuation)
    _value(report, "open_at_observation_end_count", 1)
    _value(report, "open_realized_net_pnl", 32)
    metadata = json.loads(json.dumps(completion.to_metadata(), allow_nan=False))
    assert metadata["open_unrealized_pnl"] == valuation
    assert ActionCompletionV1.from_metadata(metadata) == completion


@pytest.mark.parametrize("valuation,expected", [(None, None), (0., -9.), (7., -2.)])
def test_mixed_legacy_and_v2_open_unrealized_is_whole_action_once(valuation, expected):
    legacy = RecordedOutcome(trade_id="B-open", action_id="B", symbol="BTC", side="long",
        currency="USDT", closed_at_ns=None, close_sequence=3, net_pnl=4., open_unrealized_pnl=-9.)
    completion = _completion(open_unrealized_pnl=valuation,
        valuation_witness=None if valuation is None else "whole-action mark")
    rosters = (_roster(completion), ActionRoster(action_id="B", outcome_ids=("B-open",),
        shared_net_adjustment=0., allocation_witness="all costs allocated"))
    report = reduce_ledger(_observations(_legs() + (legacy,), rosters), _contract())
    metric = report.metric("closed_action.open_unrealized_pnl")
    if expected is None:
        assert metric.status == "unavailable" and metric.value is None
    else:
        _value(report, "open_unrealized_pnl", expected)
    _value(report, "closed_count", 0)
    _value(report, "open_at_observation_end_count", 2)
    _value(report, "open_realized_net_pnl", 36)


@pytest.mark.parametrize("closed,valuation,witness", [
    (False, 0., None), (False, 7., " "), (False, None, "mark"),
    (False, True, "mark"), (False, float("nan"), "mark"),
    (False, float("inf"), "mark"), (True, 0., "mark"),
])
def test_open_valuation_rejects_missing_witness_nonfinite_values_and_closed_status(closed, valuation, witness):
    constructor = _closed if closed else _completion
    with pytest.raises(ValueError):
        constructor(open_unrealized_pnl=valuation, valuation_witness=witness)


@pytest.mark.parametrize("field,basis", [
    ("gross_pnl", "included_in_fill_price"), ("allocated_fee", "included_in_fill_price"),
    ("allocated_funding_cost", "included_in_fill_price"),
    ("allocated_slippage_cost", "recorded_separate_cost"),
])
@pytest.mark.parametrize("status", ["open", "closed"])
def test_missing_costs_are_unavailable_not_fabricated_zero(field, basis, status):
    first, second = _legs()
    records = (replace(first, **{field: None}), second)
    completion = _closed() if status == "closed" else _completion()
    report = reduce_ledger(_observations(records, (_roster(completion),)), _contract(slippage_basis=basis))
    if status == "closed":
        _unavailable(report)
    else:
        _value(report, "closed_count", 0)
        _value(report, "open_at_observation_end_count", 1)
        metric = report.metric("closed_action.open_realized_net_pnl")
        assert metric.status == "unavailable" and metric.value is None


@pytest.mark.parametrize("changes", [
    {"result_identity": "foreign-result"}, {"observed_at_ns": 31},
    {"observed_at_ns": 29, "available_at_ns": 29},
])
def test_completion_requires_exact_result_and_observation_cutoff(changes):
    with pytest.raises(ValueError):
        _observations(_legs(), (_roster(_completion(**changes)),))


@pytest.mark.parametrize("cutoff", [None, True, 30., "30"])
def test_v2_observation_cutoff_is_required_exact_integer(cutoff):
    with pytest.raises(ValueError):
        _observations(_legs(), (_roster(_completion()),), cutoff=cutoff)


@pytest.mark.parametrize("closed_at", [None, 26])
def test_closed_completion_rejects_open_or_later_closing_member(closed_at):
    first, second = _legs()
    with pytest.raises(ValueError):
        _observations((replace(first, closed_at_ns=closed_at), second), (_roster(_closed()),))


@pytest.mark.parametrize("changes", [
    {"membership_complete": False}, {"pending_obligation_ids": ("debt",)},
    {"terminal_at_ns": None}, {"terminal_sequence": None},
    {"completion_witness": None}, {"completion_witness": " "},
    {"terminal_at_ns": 31}, {"available_at_ns": 31},
])
def test_closed_completion_requires_complete_terminal_evidence(changes):
    with pytest.raises(ValueError):
        _closed(**changes)


@pytest.mark.parametrize("changes", [
    {"terminal_at_ns": 25}, {"terminal_sequence": 7}, {"completion_witness": "cancel acknowledged"},
    {"pending_obligation_ids": ("debt", "debt")}, {"pending_obligation_ids": ("",)},
    {"membership_complete": 1}, {"status": "complete"},
])
def test_open_completion_cannot_smuggle_terminal_or_malformed_authority(changes):
    with pytest.raises(ValueError):
        _completion(**changes)


@pytest.mark.parametrize("field", ["observed_at_ns", "available_at_ns", "terminal_at_ns", "terminal_sequence"])
@pytest.mark.parametrize("value", [True, 25., "25"])
def test_completion_clocks_do_not_accept_boolean_float_or_string(field, value):
    with pytest.raises(ValueError):
        _closed(**{field: value})


@pytest.mark.parametrize("field", ["source_identity", "request_identity"])
def test_source_and_request_are_provenance_not_external_authentication(field):
    original = _observations(_legs(), (_roster(_completion()),))
    changed = _observations(_legs(), (_roster(_completion(**{field: "other-explicit-provenance"})),))
    assert original.identity != changed.identity
    _value(reduce_ledger(changed, _contract()), "open_realized_net_pnl", 32)
    with pytest.raises(ValueError):
        _completion(**{field: " "})


def test_full_json_metadata_high_string_identities_and_integer_clocks_roundtrip():
    high_id = "18446744073709551615"
    clock = 9007199254740993
    completion = _closed(action_id=high_id, source_identity=high_id, request_identity=high_id,
        result_identity=high_id, observed_at_ns=clock + 2, available_at_ns=clock + 1,
        terminal_at_ns=clock, terminal_sequence=18446744073709551615)
    roster = _roster(completion, action_id=high_id, outcome_ids=(high_id,))
    encoded = json.loads(json.dumps(roster.to_metadata(), allow_nan=False))
    assert set(encoded) == {"action_id", "outcome_ids", "shared_net_adjustment", "allocation_witness", "completion", "schema"}
    assert set(encoded["completion"]) == {"action_id", "source_identity", "request_identity", "result_identity",
        "observed_at_ns", "available_at_ns", "membership_complete", "status", "pending_obligation_ids",
        "terminal_at_ns", "terminal_sequence", "completion_witness", "open_unrealized_pnl", "valuation_witness", "schema"}
    assert encoded["schema"] == "quantbt.action-roster.v2"
    assert encoded["completion"]["schema"] == "quantbt.action-completion.v1"
    assert encoded["outcome_ids"] == [high_id]
    assert encoded["completion"]["action_id"] == high_id
    assert encoded["completion"]["terminal_at_ns"] == clock
    assert type(encoded["completion"]["terminal_at_ns"]) is int
    assert encoded["completion"]["terminal_sequence"] == 18446744073709551615
    assert encoded["completion"]["open_unrealized_pnl"] is None
    assert encoded["completion"]["valuation_witness"] is None
    assert ActionCompletionV1.from_metadata(encoded["completion"]) == completion
    assert ActionRosterV2.from_metadata(encoded) == roster


@pytest.mark.parametrize("kind", ["completion", "roster", "nested_completion"])
@pytest.mark.parametrize("mutation", ["missing", "extra", "schema", "sequence"])
def test_metadata_rejects_missing_extra_wrong_version_and_nonsequence_fields(kind, mutation):
    metadata = _roster(_completion()).to_metadata() if kind != "completion" else _completion().to_metadata()
    target = metadata["completion"] if kind == "nested_completion" else metadata
    if mutation == "missing":
        del target["schema"]
    elif mutation == "extra":
        target["unexpected"] = True
    elif mutation == "schema":
        target["schema"] = "quantbt.unknown.v99"
    else:
        target["outcome_ids" if kind == "roster" else "pending_obligation_ids"] = "not-a-sequence"
    reader = ActionCompletionV1.from_metadata if kind == "completion" else ActionRosterV2.from_metadata
    with pytest.raises(ValueError):
        reader(metadata)


def test_mutable_constructor_and_metadata_sequences_are_detached_and_values_frozen():
    pending, members = ["debt"], ["A-long", "A-short"]
    completion = _completion(pending_obligation_ids=pending)
    roster = _roster(completion, outcome_ids=members)
    records, rosters = list(_legs()), [roster]
    obs = _observations(records, rosters)
    before = obs.identity
    pending.append("order")
    members.clear()
    records.clear()
    rosters.clear()
    metadata = roster.to_metadata()
    metadata["completion"]["pending_obligation_ids"].clear()
    metadata["outcome_ids"].clear()
    assert completion.pending_obligation_ids == ("debt",)
    assert roster.outcome_ids == ("A-long", "A-short")
    assert len(obs.records) == 2 and obs.rosters == (roster,) and obs.identity == before
    for value, field, replacement in ((completion, "status", "closed"), (roster, "outcome_ids", ()),
            (obs, "valuation_time_ns", 31)):
        with pytest.raises(FrozenInstanceError):
            setattr(value, field, replacement)


def test_foreign_action_missing_members_and_duplicate_ownership_fail_closed():
    with pytest.raises(ValueError):
        _roster(_completion(action_id="foreign"))
    with pytest.raises(ValueError):
        _roster(_completion(), outcome_ids=("A-long", "A-long"))
    with pytest.raises(ValueError):
        _observations(_legs(), (_roster(_completion()), _roster(_completion())))
    for rosters in (
        (_roster(_completion(), outcome_ids=("missing",)),),
        (_roster(_completion(), outcome_ids=("A-long",)),),
        (_roster(_completion()), _roster(_completion(action_id="B"), action_id="B", outcome_ids=("A-long",))),
    ):
        _unavailable(reduce_ledger(_observations(_legs(), rosters), _contract()))


def test_legacy_roster_asdict_and_ledger_identity_preserve_exact_golden_payload():
    row = RecordedOutcome(trade_id="legacy-leg", symbol="BTC", side="long", currency="USDT",
        closed_at_ns=10, close_sequence=1, action_id="legacy", net_pnl=7.)
    roster = ActionRoster(action_id="legacy", outcome_ids=("legacy-leg",),
        shared_net_adjustment=-2., allocation_witness="legacy allocation")
    golden_roster = dict(action_id="legacy", outcome_ids=("legacy-leg",),
        shared_net_adjustment=-2., allocation_witness="legacy allocation")
    assert asdict(roster) == golden_roster
    payload = dict(records=[dict(trade_id="legacy-leg", symbol="BTC", side="long", currency="USDT",
        closed_at_ns=10, close_sequence=1, opened_at_ns=None, action_id="legacy", net_pnl=7.,
        gross_pnl=None, allocated_fee=None, allocated_funding_cost=None, allocated_slippage_cost=None,
        open_unrealized_pnl=None, holding_bars=None, initial_risk=None, return_denominator=None,
        mfe_net_pnl=None, mae_net_pnl=None, excursion_witness=None, close_reason=None)],
        rosters=[golden_roster], matching="position_episode", valuation_time_ns=30,
        coverage=dict(result_identity="literal-result", producer="literal-source", profile="audit",
            ledger="complete", retained_rows=1, dropped_rows=0, reason=None))
    expected = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False,
        separators=(",", ":")).encode("utf-8")).hexdigest()
    obs = _observations((row,), (roster,))
    assert obs.identity == expected
    report = reduce_ledger(obs, _contract())
    _value(report, "closed_count", 1)
    _value(report, "net_pnl", 5)
    assert report.input_identity == expected


@pytest.mark.parametrize("changes", [{"allocation_witness": " "}, {"outcome_ids": (" ",)}])
def test_versioned_roster_rejects_blank_allocation_or_members(changes):
    with pytest.raises(ValueError, match="nonblank"):
        _roster(_completion(), **changes)
