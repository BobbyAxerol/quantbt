"""Family facade integration with the existing financial order owner."""
from dataclasses import replace
from types import MappingProxyType

from ..contracts._shared import ContractError
from .financial_family_adapter import validate_family_request
from .financial_order_adapter import run_native_financial_orders


def run_native_family(family_spec, request, *, facade, strategy, input_mode, report_level):
    metadata = validate_family_request(family_spec, request, facade=facade,
        arb_type=family_spec.family if facade == "arbitrage" else None,
        input_mode=input_mode, report_level=report_level)
    bindings = {value.definition.symbol: value for value in family_spec.instruments}

    def validate_commands(commands):
        for command in commands:
            if command.action == "place":
                binding = bindings.get(command.symbol)
                if binding is None or command.account not in binding.accounts:
                    raise ContractError("FAMILY_PARTITION", "commands",
                                        "callback command is outside its bound account/instrument scope")

    result = run_native_financial_orders(request, strategy=strategy, input_mode=input_mode,
        report_level=report_level, command_validator=validate_commands)
    values = dict(result.metadata)
    values.update(metadata)
    values["family_binding_status"] = "EXECUTED_ON_SHARED_NATIVE_OWNER"
    return replace(result, metadata=MappingProxyType(values))
