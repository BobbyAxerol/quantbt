"""Fixture construction only; QuantBT remains the sole runtime authority."""
from dataclasses import replace

from quantbt import QuantBTEndpoint
from quantbt.contracts.identity import AssetIdentityV1, AccountIdentityV1, InstrumentIdentityV1
from quantbt.core.financial_family import (
    FamilyAssetBinding, FamilyAccountBinding, FamilyInstrumentBinding, FamilyExecutionSpec,
)
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile,
)
from quantbt.core.package_execution import PackageExecutionBundle

DAY = 86_400_000_000_000


def price(value, at=0, *, age=10_000):
    return FinancialPrice(value, at, at, maximum_age_ns=age)


def carry(identifier, kind, payload, at=0, **changes):
    values = dict(event_id=identifier, kind=kind, payload=tuple(payload),
        economic_at=at, available_at=at, received_at=at,
        source_id=identifier, source_sequence=0)
    values.update(changes)
    return CarryEvent(**values)


def command(index, symbol, side, count, *, price=100, account=0, unit="lots", tif="gtc", **changes):
    value = OrderExecutionCommand(command_id=100_000*(index+1),
        order_id=100_000*(index+1), task_id=index+1, revision_id=1,
        action="place", account=account, symbol=symbol, side=side,
        style="limit", price_ticks=price, tif=tif, demand_unit=unit,
        demand_count=count, reduce_only=False, post_only=False)
    return replace(value, **changes)


def spot(symbol, base, quote, *, fees=(), quantity_quantum="0.01"):
    return OrderExecutionInstrument(symbol=symbol, definition_revision=1, kind="spot",
        base=base, quote=quote, price_quantum="1", quantity_quantum=quantity_quantum,
        minimum_lots=1, maximum_lots=100_000_000, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=100_000, maker_fees=fees, taker_fees=fees)


def position(symbol, instrument, *, fees=(), quantity_quantum="1"):
    return OrderExecutionInstrument(symbol=symbol, definition_revision=1, kind="position",
        instrument=instrument, price_quantum="1", quantity_quantum=quantity_quantum,
        minimum_lots=1, maximum_lots=100_000_000, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=100_000, maker_fees=fees, taker_fees=fees)


def opportunity(index, symbol, side, at, price, lots):
    return OrderExecutionOpportunity(event_id=10_000+index, source_id=10_000+index,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
        liquidity_id=10_000+index, symbol=symbol, side=side, price_ticks=price,
        lots=lots, role="taker", maximum_age_ns=1000)


def request(plans, bindings, opportunities, *, currencies=3, accounts=(0,),
            cash=100_000, as_of=100, retention="audit", **changes):
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=128, maximum_reports_per_order=64,
        maximum_commands_per_callback=64, submit_latency_ns=0, cancel_latency_ns=2,
        amend_latency_ns=0, feedback_latency_ns=0), instruments=tuple(bindings),
        opportunities=tuple(opportunities),
        package_bundle=PackageExecutionBundle(plans=tuple(plans)) if plans else None)
    values = dict(accounts=accounts, currencies=(FinancialCurrency("0.01"),)*currencies,
        operations=(), as_of=as_of, reporting_currency=0,
        fx=tuple(price(1) for _ in range(currencies)),
        opening_balances=((accounts[0], 0, (cash, 0, 0, 0, 0, 0, 0)),),
        admission="model_proposal", retention=retention, order_bundle=bundle)
    values.update(changes)
    return FinancialReplayRequest(**values)


def family_spec(value, family="portfolio", *, partitions=None):
    partitions = partitions or {account: "venue" for account in value.accounts}
    accounts = tuple(FamilyAccountBinding(account=account,
        identity=AccountIdentityV1(partitions[account], "entity", f"account-{account}", "sub"))
        for account in value.accounts)
    domains = ["orders"]
    for name, present in (("carry", value.carry_bundle is not None),
                          ("products", value.product_bundle is not None),
                          ("packages", value.order_bundle.package_bundle is not None)):
        if present:
            domains.append(name)
    if family == "cross_exchange":
        domains.append("prefunded_partitions")
    return FamilyExecutionSpec(family=family, accounts=accounts,
        assets=tuple(FamilyAssetBinding(currency=i, identity=AssetIdentityV1("issuer", "network", f"asset-{i}"))
                     for i in range(len(value.currencies))),
        instruments=tuple(FamilyInstrumentBinding(definition=definition,
            alias=f"symbol-{definition.symbol}",
            identity=InstrumentIdentityV1(partitions[value.accounts[0]] if family != "cross_exchange"
                                         else partitions[definition.symbol], "entity", f"instrument-{definition.symbol}"),
            accounts=value.accounts if family != "cross_exchange" else (definition.symbol,))
            for definition in value.order_bundle.instruments), domain_requirements=tuple(domains))


def run(value, *, strategy=None, family="portfolio", facade=None, partitions=None):
    spec = family_spec(value, family, partitions=partitions)
    kwargs = dict(input_mode="strategy" if strategy else "orders", backend="rust",
                  accounting_backend="native_currency_v1", report_level=value.retention)
    if facade == "options":
        endpoint = QuantBTEndpoint.options(financial_family=spec, **kwargs)
    elif family != "portfolio":
        endpoint = QuantBTEndpoint.arbitrage(family, spec, **kwargs)
    else:
        endpoint = QuantBTEndpoint.portfolio(financial_family=spec, **kwargs)
    return endpoint.simulate(financial_request=value, strategy=strategy)


def balances(result):
    native = getattr(result, "native", result)
    return {tuple(map(int, keys)): tuple(map(int, values)) for keys, values in zip(
        native.balance_keys.reshape(-1, 2), native.balance_counts.reshape(-1, 7), strict=True)}


def rows(output, name):
    _name, _dtype, width, columns = next(row for row in output.array_schema if row[0] == name)
    return [dict(zip(columns, (item.item() for item in row), strict=True))
        for row in getattr(output, name).reshape(-1, width)]
