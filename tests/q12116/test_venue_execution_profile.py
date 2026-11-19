"""Pure profile, source-rights and legacy lowering tests; no account creation."""
from copy import deepcopy
from dataclasses import replace
from decimal import localcontext
import json
import pickle

import pandas as pd
import pytest

from quantbt.adapters.venue_execution import (VenueExecutionProfileV1,
    VenueOrderSpecV1, VenueAttachedExitV1, amount, validate_context, validate_order)
from quantbt.contracts.profiles import RevisionWindowV1
from quantbt.contracts.numeric import DecimalQuantumV1
from tests.q12116.venue_profile_fixtures import context, execution_config, execution_index


def _mapped(venue="binance_usdm", order=None, **changes):
    if venue=="binance_usdm":
        from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter as Adapter
    else:
        from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter as Adapter
    ctx=context(venue,**changes)
    return Adapter(ctx).translate(order or VenueOrderSpecV1(1,"limit",10,limit_ticks=1000))


@pytest.mark.parametrize("venue",("binance_usdm","okx_swap"))
def test_supported_typed_context_is_pure_and_explicit(venue):
    ctx=context(venue)
    validate_context(ctx,venue,"base" if venue=="binance_usdm" else "contracts")
    assert ctx.profile.fingerprint==deepcopy(ctx.profile).fingerprint


@pytest.mark.parametrize("url",("http://example.com","https://user:secret@example.com","https://@example.com",
    "https://example.com/rules?api_key=secret","/relative",""))
def test_profile_requires_credential_free_https_sources(url):
    with pytest.raises(ValueError):
        VenueExecutionProfileV1("binance_usdm","rev",RevisionWindowV1(0,0),(url,))


def test_source_revision_and_knowledge_identity_are_not_omitted():
    original=context().profile
    assert replace(original,revision="rev2").fingerprint!=original.fingerprint
    assert replace(original,window=RevisionWindowV1(0,1)).fingerprint!=original.fingerprint
    assert replace(original,source_urls=("https://example.com/revision",)).fingerprint!=original.fingerprint


def test_profile_sources_have_finite_count_and_field_bounds():
    original=context().profile
    with pytest.raises(ValueError):
        replace(original,source_urls=tuple("https://example.com/"+str(i) for i in range(9)))
    with pytest.raises(ValueError,match="2048-character"):
        replace(original,source_urls=("https://example.com/"+"x"*2048,))


def test_direct_mapping_rejects_oversized_json_before_parsing():
    mapped=_mapped()
    with pytest.raises(ValueError,match="64 KiB"):
        replace(mapped,payload_json=" "*65537)


def test_counterfactual_is_explicit_not_historical_source_authentication():
    ctx=context()
    profile=replace(ctx.profile,window=RevisionWindowV1(0,2000*10**9,basis="current_rules_counterfactual"))
    with pytest.raises(ValueError,match="not available"):
        validate_context(replace(ctx,profile=profile),"binance_usdm","base")
    cf=replace(ctx,profile=profile,allow_counterfactual=True)
    validate_context(cf,"binance_usdm","base")
    with pytest.raises(ValueError,match="future knowledge"):
        replace(ctx,known_at_ns=ctx.decision_ns+1)


@pytest.mark.parametrize("window",(RevisionWindowV1(0,0,1000*10**9),RevisionWindowV1(0,1001*10**9)))
def test_definition_must_be_valid_on_both_cutoffs(window):
    ctx=context();ctx=replace(ctx,definition=replace(ctx.definition,window=window))
    with pytest.raises(ValueError,match="not available"):
        validate_context(ctx,"binance_usdm","base")


@pytest.mark.parametrize("changes",({"position_mode":"hedge"},{"margin_mode":"isolated"}))
def test_account_modes_are_not_silent_netting(changes):
    with pytest.raises(NotImplementedError,match="net/cross"):
        validate_context(context(**changes),"binance_usdm","base")


@pytest.mark.parametrize("changes",({"lots":True},{"lots":1.5},{"limit_ticks":True},{"trigger_ticks":True},
    {"side":True},{"reduce_only":1},{"post_only":0},{"close_all":1}))
def test_counts_and_flags_do_not_coerce(changes):
    values=dict(side=1,kind="limit",lots=10,limit_ticks=1000);values.update(changes)
    with pytest.raises((TypeError,ValueError)):
        VenueOrderSpecV1(**values)


@pytest.mark.parametrize("kind,limit,trigger",(("market",1,None),("limit",None,None),
    ("stop_market",1,2),("stop_limit",1,None),("take_profit_market",None,None)))
def test_irrelevant_or_missing_price_fields_reject(kind,limit,trigger):
    with pytest.raises(ValueError,match="fields"):
        VenueOrderSpecV1(1,kind,10,limit_ticks=limit,trigger_ticks=trigger)


def test_explicit_quantity_minimum_is_not_rounded_or_invented():
    ctx=context(minimum_lots=2)
    with pytest.raises(ValueError,match="minimum_lots"):
        validate_order(ctx,VenueOrderSpecV1(1,"market",1))
    validate_order(ctx,VenueOrderSpecV1(1,"market",2))


@pytest.mark.parametrize("minimum",("-1","NaN","Infinity",True,1.5))
def test_minimum_notional_is_explicit_finite_nonnegative_decimal(minimum):
    with pytest.raises((TypeError,ValueError)):
        context(minimum_notional=minimum)


def test_decimal_strings_do_not_depend_on_ambient_decimal_context():
    with localcontext() as settings:
        settings.prec=2
        assert amount(DecimalQuantumV1("0.00000001"),123456789)=="1.23456789"


def test_detached_payload_and_copy_pickle_preserve_fingerprint():
    mapped=_mapped()
    payload=mapped.payload;payload["quantity"]="100000"
    assert mapped.payload["quantity"]=="0.010"
    assert deepcopy(mapped).fingerprint==mapped.fingerprint
    assert pickle.loads(pickle.dumps(mapped)).fingerprint==mapped.fingerprint
    metadata=mapped.to_metadata();metadata["payload"]["quantity"]="2"
    assert mapped.payload["quantity"]=="0.010"


def test_tampered_payload_cannot_be_certified_or_lowered():
    original=_mapped();payload=original.payload;payload["quantity"]="999"
    invalid=replace(original,payload_json=json.dumps(payload))
    with pytest.raises(ValueError,match="typed inputs"):
        invalid.to_metadata()
    with pytest.raises(ValueError,match="typed inputs"):
        invalid.to_order_command(pd.Timestamp("2026-11-19",tz="UTC"),
            execution_config=execution_config(original.context),execution_index=execution_index(),allow_modeled_execution=True)


@pytest.mark.parametrize("venue",("binance_usdm","okx_swap"))
def test_ordinary_lowering_requires_explicit_matched_account_and_grids(venue):
    mapped=_mapped(venue);config=execution_config(mapped.context)
    timestamp=execution_index()[1]
    with pytest.raises(ValueError,match="modeled-execution consent"):
        mapped.to_order_command(timestamp,execution_config=config,execution_index=execution_index())
    command=mapped.to_order_command(timestamp,execution_config=config,execution_index=execution_index(),allow_modeled_execution=True)
    assert command.symbol=="ETH"
    assert command.qty==(.01 if venue=="binance_usdm" else 10.)
    assert command.price==100.
    assert command.metadata["venue_modeled_execution_binding_v2"]["multiplier"]==("1" if venue=="binance_usdm" else "0.1")
    assert command.metadata["venue_execution_mapping_v1"]["venue_execution_equivalence"] is False


@pytest.mark.parametrize("changes",({"contract_size":1.}, {"symbols":["OTHER"]}, {"instruments":None},
    {"execution_contract":None}, {"qty_step":2.}, {"min_qty":2.}))
def test_okx_default_multiplier_and_other_config_drift_reject(changes):
    mapped=_mapped("okx_swap");config=replace(execution_config(mapped.context),**changes)
    with pytest.raises((ValueError,NotImplementedError)):
        mapped.to_order_command(execution_index()[1],execution_config=config,execution_index=execution_index(),allow_modeled_execution=True)


@pytest.mark.parametrize("order",(VenueOrderSpecV1(-1,"take_profit_market",10,trigger_ticks=1100),
    VenueOrderSpecV1(-1,"stop_market",10,trigger_ticks=900,trigger_source="mark"),
    VenueOrderSpecV1(1,"limit",10,limit_ticks=1000,post_only=True)))
def test_unsupported_lowering_does_not_weaken_venue_semantics(order):
    mapped=_mapped(order=order)
    with pytest.raises(NotImplementedError,match="not representable"):
        mapped.to_order_command(pd.Timestamp("2026-11-19",tz="UTC"),
            execution_config=execution_config(mapped.context),execution_index=execution_index(),allow_modeled_execution=True)


def test_exact_payload_does_not_authorize_lossy_float_lowering():
    mapped=_mapped("okx_swap",order=VenueOrderSpecV1(1,"market",2**53+1))
    assert mapped.payload["sz"]==str(2**53+1)
    with pytest.raises(ValueError,match="exact tick/lot count"):
        mapped.to_order_command(execution_index()[1],
            execution_config=execution_config(mapped.context),execution_index=execution_index(),allow_modeled_execution=True)


def test_valid_gtd_payload_does_not_authorize_a_later_expired_command():
    ctx=context(decision_ns=pd.Timestamp("2026-11-18T23:00Z").value)
    order=VenueOrderSpecV1(1,"limit",10,limit_ticks=1000,tif="gtd",expires_at_ns=execution_index()[0].value)
    mapped=_mapped(order=order,decision_ns=ctx.decision_ns)
    with pytest.raises(ValueError,match="expired at"):
        mapped.to_order_command(execution_index()[1],
            execution_config=execution_config(ctx),execution_index=execution_index(),allow_modeled_execution=True)


def test_preflight_lot_loss_is_rejected_without_clipping_or_core_rounding_change():
    from quantbt.core.constraints import quantize_signed_quantity
    from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
    from quantbt.contracts.numeric import RoundingMode
    ctx=context();ctx=replace(ctx,definition=replace(ctx.definition,quantity_step=DecimalQuantumV1("0.1")))
    mapped=BinanceUsdMExecutionAdapter(ctx).translate(VenueOrderSpecV1(1,"limit",44032,limit_ticks=1000))
    assert mapped.payload["quantity"]=="4403.2"
    actual=quantize_signed_quantity(4403.2,100.,1.,.1,0.,0.)
    assert actual==4403.1
    assert ctx.definition.quantity_step.count(actual,RoundingMode.HALF_EVEN)==44031
    with pytest.raises(ValueError,match="preflight cannot preserve"):
        mapped.to_order_command(execution_index()[1],
            execution_config=execution_config(ctx),execution_index=execution_index(),allow_modeled_execution=True)
    assert mapped.payload["quantity"]=="4403.2"


def test_sub_ulp_preflight_float_artifact_is_not_a_different_lot_count():
    from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
    ctx=context();ctx=replace(ctx,definition=replace(ctx.definition,quantity_step=DecimalQuantumV1("0.1")))
    mapped=BinanceUsdMExecutionAdapter(ctx).translate(VenueOrderSpecV1(1,"limit",3,limit_ticks=1000))
    command=mapped.to_order_command(execution_index()[1],
        execution_config=execution_config(ctx),execution_index=execution_index(),allow_modeled_execution=True)
    assert command.qty==.3 and mapped.payload["quantity"]=="0.3"


@pytest.mark.parametrize("changes",({"order_ticks":-1},{"trigger_source":"mark"},{"trigger_ticks":1100}))
def test_resting_attached_tp_has_no_trigger_or_market_substitution(changes):
    values=dict(kind="tp",trigger_ticks=None,order_ticks=1100,tp_kind="limit");values.update(changes)
    with pytest.raises(ValueError):VenueAttachedExitV1(**values)
