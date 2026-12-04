"""Source-only report controls: fake typed producer, actual shared reducer."""

import builtins
from collections.abc import Mapping
from dataclasses import dataclass, replace
import json
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting import completed_outcomes as completed_module
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome


PRODUCER_MODULE = "quantbt.core.executed_outcomes"
SOURCE_MODULE = "quantbt.core.outcome_source"
SOURCE_KEY = "executed_outcome_source_v1"
GROUP_FIELDS = {
    "version", "status", "population", "reason", "currency", "result_identity",
    "source_identity", "source", "contract_identity", "contract", "input_identity",
    "metrics", "provenance", "closed_action",
}


class Unreadable:
    def __getattr__(self, name):
        raise AssertionError(f"report must not read {name}")

    def __iter__(self):
        raise AssertionError("report must not scan bars, fills or trace")

    def __len__(self):
        raise AssertionError("report must not inspect retained row counts")

    def __bool__(self):
        raise AssertionError("report must not inspect trace truthiness")


class MetadataOnlyResult(Unreadable):
    def __init__(self, metadata):
        self.metadata = metadata


class SingleLookupMetadata(Mapping):
    def __init__(self, source):
        self.source = source
        self.lookups = 0

    def __getitem__(self, key):
        assert key == SOURCE_KEY
        self.lookups += 1
        return self.source

    def __iter__(self):
        raise AssertionError("metadata must not be scanned")

    def __len__(self):
        raise AssertionError("metadata size must not be queried")


@pytest.fixture
def producer(monkeypatch):
    # Replace the cold producer without importing it or invoking an account.
    @dataclass(frozen=True, kw_only=True)
    class ExecutedOutcomeSourceV1:
        result_identity: str = "admitted-completed-result"
        currency: str = "USD"

        def to_metadata(self):
            return dict(result_identity=self.result_identity, currency=self.currency)

    @dataclass(frozen=True, kw_only=True)
    class ProducedOutcomesV1:
        source: ExecutedOutcomeSourceV1
        ledger: LedgerObservations
        contract: ReportingContractV1

    class OutcomeUnavailable(LookupError):
        pass

    class OutcomeInvalid(ValueError):
        pass

    module = ModuleType(PRODUCER_MODULE)
    module.ExecutedOutcomeSourceV1 = ExecutedOutcomeSourceV1
    module.ProducedOutcomesV1 = ProducedOutcomesV1
    module.OutcomeUnavailable = OutcomeUnavailable
    module.OutcomeInvalid = OutcomeInvalid
    module.produce_completed_outcomes = Mock(side_effect=AssertionError("unexpected producer call"))
    source_module = ModuleType(SOURCE_MODULE)
    source_module.ExecutedOutcomeSourceV1 = ExecutedOutcomeSourceV1
    monkeypatch.setitem(sys.modules, SOURCE_MODULE, source_module)
    monkeypatch.setitem(sys.modules, PRODUCER_MODULE, module)
    return module


def production(producer, rows=(), *, coverage="complete", horizon=100):
    source = producer.ExecutedOutcomeSourceV1()
    rows = tuple(rows)
    contract = ReportingContractV1(
        scope="full", unit="closed_trade", currency="USD", baseline_equity=1000.,
        baseline_time_ns=0, scope_end_ns=100, sampling="observed_bar", annual_periods=365.,
        equity_clock="recorded_event", matching="position_episode",
        ledger_scope="closed_in_scope_lifetime",
    )
    ledger = LedgerObservations(
        records=rows, matching="position_episode", valuation_time_ns=horizon,
        coverage=ReportingCoverageV1(
            result_identity=source.result_identity, producer="fake recorded native facts",
            profile="audit", ledger=coverage,
            retained_rows=len(rows) if coverage in {"complete", "truncated"} else 0,
            dropped_rows=1 if coverage == "truncated" else 0,
            reason=None if coverage == "complete" else "outcomes not completely retained",
        ),
    )
    produced = producer.ProducedOutcomesV1(source=source, ledger=ledger, contract=contract)
    producer.produce_completed_outcomes.side_effect = None
    producer.produce_completed_outcomes.return_value = produced
    result = MetadataOnlyResult({SOURCE_KEY: source, "canonical_trace_v2": Unreadable()})
    return result, produced


def row(sequence, *, net=None, gross=None, fee=0., funding=0., closed=True, currency="USD"):
    return RecordedOutcome(
        trade_id=f"native-episode-{sequence}", symbol="X", side="long", currency=currency,
        opened_at_ns=0, closed_at_ns=10 + sequence if closed else None,
        close_sequence=sequence, net_pnl=net, gross_pnl=gross,
        allocated_fee=fee, allocated_funding_cost=funding, allocated_slippage_cost=3.,
    )


def metrics(group):
    return {item["metric_id"].removeprefix("reporting.closed_trade."): item
            for item in group["metrics"]}


def assert_group(group, status):
    assert set(group) == GROUP_FIELDS
    assert group["version"] == "quantbt.closed-outcomes-report.v1"
    assert group["population"] == "closed_position_episode"
    assert group["status"] == status
    assert isinstance(group["metrics"], list)
    if status == "available":
        assert group["reason"] is None
    else:
        assert group["reason"]
    assert group["closed_action"]["status"] == "unavailable"
    assert "native authoritative action roster" in group["closed_action"]["reason"]
    assert group["closed_action"]["metrics"] == []
    assert json.loads(json.dumps(group, allow_nan=False)) == group


@pytest.mark.parametrize("metadata", [None, [], {}, {"canonical_trace_v2": Unreadable()},
                                     {SOURCE_KEY: {"identity": "not-typed"}}])
def test_absent_authority_does_not_import_producer_or_inspect_result(monkeypatch, metadata):
    monkeypatch.delitem(sys.modules, PRODUCER_MODULE, raising=False)
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert not name.startswith("quantbt.core"), "missing source must not import its owner"
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    cold_import = Mock(side_effect=AssertionError("missing source must not import its producer"))
    monkeypatch.setattr(completed_module, "import_module", cold_import)
    group = completed_outcome_metrics(MetadataOnlyResult(metadata))
    assert_group(group, "unavailable")
    assert group["metrics"] == []
    assert group["currency"] is None
    assert group["contract"] is group["source"] is group["result_identity"] is None
    cold_import.assert_not_called()


@pytest.mark.parametrize("source", [None, "recorded-source-identity", {},
                                   SimpleNamespace(identity="untyped", result_identity="untyped")])
def test_unknown_source_is_one_lookup_even_with_loaded_producer(producer, monkeypatch, source):
    metadata = SingleLookupMetadata(source)
    cold_import = Mock(side_effect=AssertionError("unknown source must not import its producer"))
    monkeypatch.setattr(completed_module, "import_module", cold_import)
    group = completed_outcome_metrics(MetadataOnlyResult(metadata))
    assert_group(group, "unavailable")
    assert metadata.lookups == 1
    producer.produce_completed_outcomes.assert_not_called()
    cold_import.assert_not_called()
    assert group["metrics"] == []


def test_typed_source_admits_cold_import_without_preloaded_producer(producer, monkeypatch):
    result, _ = production(producer, (row(0, net=7.),))
    monkeypatch.delitem(sys.modules, PRODUCER_MODULE)
    cold_import = Mock(return_value=producer)
    monkeypatch.setattr(completed_module, "import_module", cold_import)
    group = completed_outcome_metrics(result)
    assert_group(group, "available")
    cold_import.assert_called_once_with(PRODUCER_MODULE)
    producer.produce_completed_outcomes.assert_called_once_with(result)


def test_actual_reducer_net_after_cost_population_pf_expectancy_and_open_residual(producer):
    rows = (
        row(0, gross=120., fee=5., funding=-2.),
        row(1, gross=2., fee=3.),
        row(2, gross=-10., fee=1., funding=2.),
        row(3, gross=4., fee=4.),
        row(4, gross=20., fee=2., funding=-1., closed=False),
    )
    result, produced = production(producer, rows)
    expected = reduce_ledger(produced.ledger, produced.contract).to_metadata()
    group = completed_outcome_metrics(result)
    assert_group(group, "available")
    producer.produce_completed_outcomes.assert_called_once_with(result)
    for name in ("metrics", "provenance", "input_identity", "contract_identity"):
        assert group[name] == expected[name]
    actual = metrics(group)
    for name, value in dict(closed_count=4, win_count=1, loss_count=2, breakeven_count=1,
                            win_rate=.25, net_pnl=103., profit_factor=117 / 14,
                            expected_payoff=103 / 4, allocated_fee=13.,
                            allocated_funding_cost=0., open_at_observation_end_count=1,
                            open_realized_net_pnl=19.).items():
        assert actual[name]["status"] == "valid"
        assert actual[name]["value"] == pytest.approx(value)
    assert actual["open_unrealized_pnl"]["status"] == "unavailable"
    assert group["currency"] == "USD"
    assert group["contract"] == produced.contract.to_metadata()
    assert group["source"] == produced.source.to_metadata()
    assert group["source_identity"] == produced.source.result_identity
    assert group["result_identity"] == produced.ledger.coverage.result_identity
    assert all(item.action_id is None for item in produced.ledger.records)
    assert produced.ledger.records == rows
    assert result.metadata[SOURCE_KEY] is produced.source


def test_authoritative_net_is_not_charged_recorded_costs_again(producer):
    result, _ = production(producer, (row(0, net=9., gross=120., fee=5., funding=-2.),))
    group = completed_outcome_metrics(result)
    assert_group(group, "available")
    actual = metrics(group)
    assert actual["net_pnl"]["value"] == actual["expected_payoff"]["value"] == 9.
    assert actual["profit_factor"]["status"] == "no_loss"
    assert actual["profit_factor"]["value"] is None


@pytest.mark.parametrize("values", [(), (0.,), (1., 2.), (-1., -2.), (1., 0., -1.)])
def test_empty_zero_no_loss_and_loss_populations_keep_shared_finite_statuses(producer, values):
    result, produced = production(producer, tuple(row(i, net=value) for i, value in enumerate(values)))
    group = completed_outcome_metrics(result)
    assert_group(group, "available")
    assert group["metrics"] == reduce_ledger(produced.ledger, produced.contract).to_metadata()["metrics"]
    actual = metrics(group)
    assert actual["closed_count"]["value"] == len(values)
    if not values:
        assert actual["closed_count"]["status"] == "valid"
        assert actual["win_rate"]["value"] is None
        assert actual["win_rate"]["status"] == "undefined"
        assert actual["win_rate"]["reason"]
    if values and all(value > 0 for value in values):
        assert actual["profit_factor"]["status"] == "no_loss"
        assert actual["profit_factor"]["value"] is None


@pytest.mark.parametrize("exception,status,reason", [
    ("OutcomeUnavailable", "unavailable", "trace omitted or compact capture"),
    ("OutcomeUnavailable", "unavailable", "native-event route not admitted"),
    ("OutcomeUnavailable", "unavailable", "scoped/OOS result differs from source scope digest"),
    ("OutcomeInvalid", "invalid", "conflicting source authority"),
    ("OutcomeInvalid", "invalid", "result horizon or source scope digest mismatch"),
    ("OutcomeInvalid", "invalid", "currency or terminal accounting mismatch"),
])
def test_producer_unavailable_invalid_reasons_remain_explicit(producer, exception, status, reason):
    result, produced = production(producer)
    producer.produce_completed_outcomes.side_effect = getattr(producer, exception)(reason)
    group = completed_outcome_metrics(result)
    assert_group(group, status)
    assert group["reason"] == reason
    assert group["metrics"] == []
    assert group["result_identity"] == produced.source.result_identity
    producer.produce_completed_outcomes.assert_called_once_with(result)


@pytest.mark.parametrize("case", ["truncated", "omitted", "unsupported", "horizon_missing",
                                  "horizon_early", "currency", "costs", "attribution"])
def test_reducer_unavailable_population_is_not_reported_as_available_or_zero(producer, case):
    options = {"coverage": case} if case in {"truncated", "omitted", "unsupported"} else {}
    if case.startswith("horizon_"):
        options["horizon"] = None if case == "horizon_missing" else 99
    rows = (row(0, net=7., currency="EUR" if case == "currency" else "USD"),)
    if case in {"omitted", "unsupported"}:
        rows = ()
    if case == "costs":
        rows = (replace(row(0, gross=7.), allocated_fee=None),)
    result, produced = production(producer, rows, **options)
    if case == "attribution":
        produced = replace(produced, contract=replace(produced.contract, ledger_scope="in_scope_attribution"))
        producer.produce_completed_outcomes.return_value = produced
    group = completed_outcome_metrics(result)
    assert_group(group, "unavailable")
    assert group["reason"] == group["provenance"]["unavailable_reason"]
    assert group["provenance"]["population_complete"] is False
    assert group["metrics"] == reduce_ledger(produced.ledger, produced.contract).to_metadata()["metrics"]
    assert all(item["value"] is None and item["status"] == "unavailable" for item in group["metrics"])


@pytest.mark.parametrize("case", ["source_result", "ledger_result", "unit", "matching", "scoped"])
def test_produced_contract_and_identity_must_match_admitted_population(producer, monkeypatch, case):
    result, produced = production(producer, (row(0, net=7.),))
    if case == "source_result":
        produced = replace(produced, source=replace(produced.source, result_identity="other-result"))
    elif case == "ledger_result":
        produced = replace(produced, ledger=replace(produced.ledger,
            coverage=replace(produced.ledger.coverage, result_identity="other-result")))
    elif case == "unit":
        produced = replace(produced, contract=replace(produced.contract, unit="closed_action",
                                                     grouping="authoritative_action_id"))
    elif case == "matching":
        produced = replace(produced, contract=replace(produced.contract, matching="recorded_lot"))
    else:
        produced = replace(produced, contract=replace(produced.contract, scope="scoped", baseline_time_ns=5))
    producer.produce_completed_outcomes.return_value = produced
    monkeypatch.setattr("quantbt.metrics.reporting.completed_outcomes.reduce_ledger",
                        Mock(side_effect=AssertionError("reduction must not run for invalid authority/scope")))
    group = completed_outcome_metrics(result)
    assert_group(group, "unavailable" if case == "scoped" else "invalid")
    assert group["metrics"] == []


def test_numeric_overflow_keeps_shared_invalid_metrics_and_json_safe_provenance(producer):
    result, produced = production(producer, (row(0, net=1e308), row(1, net=1e308)))
    group = completed_outcome_metrics(result)
    assert_group(group, "available")
    actual = metrics(group)
    assert actual["closed_count"]["value"] == 2
    assert actual["net_pnl"]["status"] == "invalid"
    assert actual["net_pnl"]["value"] is None
    assert group["metrics"] == reduce_ledger(produced.ledger, produced.contract).to_metadata()["metrics"]
    assert group["provenance"]["population_net_sum"] is None
    assert group["provenance"]["numeric_issues"]["population_net_sum"]["status"] == "invalid"


def test_unknown_producer_failure_is_not_disguised_as_missing_authority(producer):
    result, _ = production(producer)
    producer.produce_completed_outcomes.side_effect = RuntimeError("owner failure must remain visible")
    with pytest.raises(RuntimeError, match="owner failure must remain visible"):
        completed_outcome_metrics(result)


def test_report_dictionaries_are_independent_and_do_not_mutate_recorded_source(producer):
    result, produced = production(producer, (row(0, net=7.),))
    first = completed_outcome_metrics(result)
    first["source"]["result_identity"] = "changed-report"
    first["contract"]["currency"] = "changed-report"
    first["metrics"][0]["value"] = -999.
    first["closed_action"]["metrics"].append({"action_id": "not-authority"})
    second = completed_outcome_metrics(result)
    assert_group(second, "available")
    assert second["source"] == produced.source.to_metadata()
    assert second["contract"] == produced.contract.to_metadata()
    assert metrics(second)["closed_count"]["value"] == 1
    assert produced.ledger.records[0].net_pnl == 7.
