"""Trusted legacy snapshots migrate; the public JSON reader never executes pickle."""

import base64
from copy import deepcopy
from dataclasses import replace
import json
import pickle
import subprocess
import sys

import pytest

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import ContractError
from quantbt.core.instrument_registry_v2 import InstrumentRegistryV2
from quantbt.core.prepared_execution_v2 import PreparedExecutionPlanV2
from test_q121_identity_profiles import START, HOUR, catalog_fixture, prepared_fixture
from quantbt.contracts.profiles import RevisionWindowV1
from quantbt.contracts.numeric import DecimalQuantumV1


@pytest.fixture(scope="module")
def legacy_snapshots():
    expression = """
import base64,json,pickle,pandas as pd
from quantbt import QuantBTEndpoint
frame=pd.DataFrame({'open':[100.,101.],'high':[101.,102.],'low':[99.,100.],'close':[100.,101.]},index=pd.date_range('2024-01-01',periods=2,freq='h',tz='UTC'))
market=QuantBTEndpoint.prepare_market({'PAIR':frame})
registry=QuantBTEndpoint.prepare_instruments(symbols=['PAIR'])
plan=QuantBTEndpoint.prepare_execution_plan(market=market,instruments=registry)
print(json.dumps({name:base64.b64encode(pickle.dumps(value,protocol=5)).decode() for name,value in [('market',market),('registry',registry),('plan',plan)]}))
"""
    # Only bytes emitted by our exact command, never external or user-supplied pickle.
    values = json.loads(subprocess.check_output([sys.executable, "-I", "-B", "-c", expression], cwd="/tmp"))
    return {name: pickle.loads(base64.b64decode(value)) for name, value in values.items()}


def test_known_legacy_slot_readers_fill_new_optional_fields(legacy_snapshots):
    market, registry, plan = (legacy_snapshots[name] for name in ("market", "registry", "plan"))
    assert market.capability_witness is None
    assert registry.canonical_binding is None and registry.canonical_catalog is None
    assert plan.boundary_json is None
    assert registry.metadata()["symbols"] == ["PAIR"]
    assert plan.metadata()["schema"] == "prepared-execution-v2"
    plan.require_open()


@pytest.mark.parametrize("transport", [deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_current_snapshots_reseal_arrays_and_preserve_canonical_binding(transport):
    catalog, market, registry = prepared_fixture()
    plan = QuantBTEndpoint.prepare_execution_plan(market=market, instruments=registry, catalog=catalog)
    clone = transport(plan)
    assert clone.metadata() == plan.metadata()
    clone.instruments.validate_execution(clone.market, use_funding=False)
    arrays = (clone.market.closes, clone.market.calendar.timestamps_ns,
              clone.market.calendar.symbol_maps[0].canonical_to_local)
    for values in arrays:
        assert not values.flags.writeable
        with pytest.raises(ValueError):
            values.setflags(write=True)


def test_replaced_bound_rules_cannot_keep_old_definition_or_hash():
    _, _, registry = prepared_fixture()
    with pytest.raises(ContractError, match="LEGACY_FIELD_MISMATCH"):
        replace(registry, rules=(replace(registry.rules[0], contract_multiplier=20.),))
    with pytest.raises(ContractError, match="BINDING_MISMATCH"):
        replace(registry, fingerprint="stale")


def test_midrun_new_knowledge_requires_scheduler_even_if_old_revision_has_no_end():
    catalog = catalog_fixture()
    future = replace(catalog.definitions[0], revision="2", price_tick=DecimalQuantumV1(".05"),
                     window=RevisionWindowV1(START + HOUR, START + HOUR))
    catalog = replace(catalog, definitions=(*catalog.definitions, future))
    _, market, registry = prepared_fixture(catalog=catalog)
    with pytest.raises(ContractError, match="DEFINITION_SCHEDULER_REQUIRED"):
        registry.validate_execution(market, use_funding=False)


@pytest.mark.parametrize("kind,state", [(InstrumentRegistryV2, []), (PreparedExecutionPlanV2, [None])])
def test_unknown_snapshot_field_counts_reject_explicitly(kind, state):
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        object.__new__(kind).__setstate__(state)


def test_unknown_legacy_registry_schema_is_not_a_known_reader(legacy_snapshots):
    registry = legacy_snapshots["registry"]
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        replace(registry, schema="future-registry")


def test_prepared_market_rejects_untyped_provenance_flags():
    _, market, _ = prepared_fixture()
    with pytest.raises(ContractError, match="INVALID_CAPABILITY_WITNESS"):
        replace(market, capability_witness=True)
