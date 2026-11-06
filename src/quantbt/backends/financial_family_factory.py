"""Cold construction of existing facades for explicit native financial intent."""
from .financial_family_adapter import family_factory_metadata


def family_config_values(family_spec, *, facade, backend, default_backend, kwargs,
                         arb_type=None, legacy_overrides=None):
    values = dict(kwargs)
    accounting = values.pop("accounting_backend", None)
    values.pop("financial_family", None)
    if accounting != "native_currency_v1" or backend not in (default_backend, "rust"):
        raise ValueError("family intent requires accounting_backend='native_currency_v1' and backend='rust' (or the facade default)")
    input_mode = values.pop("input_mode", "orders")
    report_level = values.pop("report_level", "audit")
    overrides = dict(legacy_overrides or {})
    overrides.update(values)
    metadata = dict(family_factory_metadata(family_spec, facade=facade, arb_type=arb_type,
        input_mode=input_mode, report_level=report_level, legacy_overrides=overrides))
    metadata["financial_family_spec"] = family_spec
    return dict(mode=facade, backend="native_event", native_backend="rust",
                report_level=report_level, metadata=metadata)
