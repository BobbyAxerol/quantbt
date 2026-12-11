"""Immutable bound financial audit facts for the cold position-episode producer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib

from .financial_execution_binding import FinancialExecutedBindingV1,is_executed_financial_binding,executed_financial_binding
from .financial_outcome_pages import (
    FinancialAuditPagesV1,
    _decode,
    _encode,
    _limit,
    collect_financial_audit_pages,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

SCHEMA = "quantbt.native_currency.executed_outcomes.v1"
PRODUCER = "native_currency_position_episodes_v1"
DEFAULT_PAGES, DEFAULT_ROWS, DEFAULT_BYTES = 4096, 200_000, 32 * 1024**2
_ROUNDS = {
    "Exact": "exact",
    "Floor": "floor",
    "Ceiling": "ceiling",
    "TowardZero": "toward_zero",
    "HalfEven": "half_even",
}
_PRODUCTS = {"Linear": "linear", "Premium": "premium", "Inverse": "inverse"}
_DOMAINS = {
    "Positive": "positive",
    "Nonnegative": "nonnegative",
    "Signed": "signed",
    "Bounded": "bounded",
}


def _fraction(value, label):
    if type(value) is not str:
        raise OutcomeInvalid("exact declared financial unit string required: " + label)
    try:
        result = Fraction(value)
    except (ValueError, ZeroDivisionError) as error:
        raise OutcomeInvalid("invalid declared financial unit: " + label) from error
    if result <= 0:
        raise OutcomeInvalid("positive declared financial unit required: " + label)
    return result


def _limits(values):
    if (
        type(values) is not tuple
        or len(values) != 3
        or any(type(value) is not int or value <= 0 for value in values)
    ):
        raise OutcomeInvalid(
            "positive exact financial source page/row/byte limits required"
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialOutcomeSourceV1:
    binding: FinancialExecutedBindingV1
    pages: FinancialAuditPagesV1
    currency_id: int
    limits: tuple[int, int, int]
    producer: str = field(default=PRODUCER, init=False)
    schema: str = field(default=SCHEMA, init=False)
    result_identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self, "result_identity", self._identity())

    def _fields(self):
        if (
            type(self) is not FinancialOutcomeSourceV1
            or not is_executed_financial_binding(self.binding)
            or type(self.pages) is not FinancialAuditPagesV1
            or type(self.producer) is not str
            or self.producer != PRODUCER
            or type(self.schema) is not str
            or self.schema != SCHEMA
        ):
            raise OutcomeInvalid("exact native financial outcome source V1 required")
        self.binding.validate()
        self.pages.validate()
        _limits(self.limits)
        if self.pages.metadata_json != self.binding.audit_header_json:
            raise OutcomeInvalid(
                "financial audit capture differs from executed owner/header binding"
            )
        header = self.pages.metadata()
        if header["financial_status"] != "COMPLETE":
            raise OutcomeUnavailable(
                "financial outcome profile requires complete financial status"
            )
        if type(self.currency_id) is not int or not 0 <= self.currency_id < 1 << 16:
            raise OutcomeInvalid("exact financial outcome currency ID required")
        currencies = self.pages.rows("account.plan_currencies")
        if len(currencies) != 1:
            raise OutcomeUnavailable(
                "financial outcomes need recorded conversion authority for multiple currencies"
            )
        if currencies[0]["currency"] != self.currency_id:
            raise OutcomeInvalid(
                "financial source currency differs from actual native definition"
            )
        _fraction(currencies[0]["quantum"], "native currency quantum")
        count = sum(len(rows) for _, rows in self.pages.section_rows)
        size = len(self.pages.metadata_json) + sum(
            len(row) for _, rows in self.pages.section_rows for row in rows
        )
        cells, rows = (
            header["page_limits"]["maximum_page_cells"],
            header["page_limits"]["page_rows"],
        )
        needed = sum(
            max(
                1,
                (n + _limit(section, rows, cells) - 1) // _limit(section, rows, cells),
            )
            for section, n in header["sections"].items()
        )
        if (
            2 * needed > self.limits[0]
            or count > self.limits[1]
            or size > self.limits[2]
        ):
            raise OutcomeUnavailable(
                "financial outcome retained capture exceeds declared source limits"
            )

    @property
    def currency(self):
        return f"currency:{self.currency_id}"

    @property
    def quantum(self):
        return self.pages.rows("account.plan_currencies")[0]["quantum"]

    @property
    def profile(self):
        if "carry.execution" in self.pages.metadata()["sections"]:
            execution = self.pages.rows("carry.execution")
            if len(execution) == 1 and execution[0]["configured"]:
                return "order_linear_position_episode_v1"
        if any(
            row["kind"] == "Correction" for row in self.pages.rows("account.operations")
        ):
            return "corrected_static_linear_position_episode_v1"
        return "static_linear_position_episode_v1"

    def _payload(self):
        return dict(
            schema=self.schema,
            producer=self.producer,
            execution_binding=self.binding.result_identity,
            audit_identity=self.pages.identity,
            currency_id=self.currency_id,
            validation_passes=2,
            limits=dict(
                maximum_total_page_reads=self.limits[0],
                maximum_population_rows=self.limits[1],
                maximum_snapshot_json_bytes=self.limits[2],
            ),
        )

    def _identity(self):
        return hashlib.sha256(_encode(self._payload())).hexdigest()

    def validate(self):
        self._fields()
        if (
            type(self.result_identity) is not str
            or self._identity() != self.result_identity
        ):
            raise OutcomeInvalid("financial outcome source identity mismatch")

    def to_metadata(self):
        self.validate()
        return dict(
            self._payload(),
            result_identity=self.result_identity,
            currency=self.currency,
            quantum=self.quantum,
            profile=self.profile,
            raw_capture=self.pages.to_metadata(),
            execution=self.binding.to_metadata(),
            authority="COMMITTED_NATIVE_FACTS_NOT_ACTION_COMPLETION",
            account_nav_reconciled=False,
            capital_basis="OPENING_AVAILABLE_NATIVE_CURRENCY_COUNTS_NOT_FX_NAV",
        )

    def __reduce__(self):
        self.validate()
        return (
            _restore,
            (
                self.binding,
                self.pages,
                self.currency_id,
                self.limits,
                self.result_identity,
            ),
        )


def _restore(binding, pages, currency, limits, identity):
    value = FinancialOutcomeSourceV1(
        binding=binding, pages=pages, currency_id=currency, limits=limits
    )
    if type(identity) is not str or value.result_identity != identity:
        raise OutcomeInvalid("transported financial outcome source identity mismatch")
    return value


def validate_financial_result(result, binding, *, funded=False):
    if type(funded) is not bool:
        raise OutcomeInvalid("exact financial funded-profile flag required")
    metadata = getattr(result, "metadata", None)
    if not isinstance(metadata, Mapping):
        raise OutcomeUnavailable("financial result metadata is not retained")
    if not is_executed_financial_binding(binding):
        raise OutcomeUnavailable(
            "financial outcomes require the actual before-execution request binding"
        )
    current_binding = executed_financial_binding(metadata)
    if not is_executed_financial_binding(current_binding):
        raise OutcomeInvalid("financial result lacks its typed executed binding")
    current_binding.validate()
    if (
        current_binding != binding
        or metadata.get("financial_execution_binding_status")
        != "BOUND_ACTUAL_EXECUTION_NOT_OUTCOME_POPULATION"
    ):
        raise OutcomeInvalid(
            "financial completed result differs from admitted execution binding"
        )
    if (
        metadata.get("financial_contract") != "native_currency_v1"
        or metadata.get("backend") != "rust"
    ):
        raise OutcomeInvalid("financial outcome native authority mismatch")
    native = getattr(result, "native", None)
    if native is None:
        raise OutcomeInvalid("bound financial result lacks its actual native owner")
    binding.validate_native(native)
    if _decode(binding.audit_header_json)["financial_status"] != "COMPLETE":
        raise OutcomeUnavailable(
            "financial outcome profile requires complete financial status"
        )
    engine = metadata.get("engine_id")
    order = engine == "native_currency_order_events_v1"
    carry = metadata.get("carry_schema")
    if (
        any(
            metadata.get(name) is not None for name in ("product_schema", "risk_schema")
        )
        or carry is not None
        and not (funded and type(carry) is int and carry == 1)
    ):
        raise OutcomeUnavailable(
            "financial outcome profile for carry/product/order/risk needs separate authority"
        )
    if funded and (type(carry) is not int or carry != 1):
        raise OutcomeUnavailable("funded outcomes require the native carry V1 profile")
    if order:
        if (
            type(metadata.get("order_schema")) is not int
            or metadata["order_schema"] != 1
        ):
            raise OutcomeUnavailable(
                "financial outcomes require the declared order V1 profile"
            )
        if metadata.get("algorithm_schema") is not None:
            raise OutcomeUnavailable(
                "financial algorithm outcome profile needs separate authority"
            )
    elif (
        engine != "native_currency_financial_events_v1"
        or metadata.get("order_schema") is not None
    ):
        raise OutcomeUnavailable(
            "financial outcome engine/profile needs separate authority"
        )
    if (
        metadata.get("retention") != "audit"
        or metadata.get("valuation_asof_ns") != binding.request.closing_ns
    ):
        raise OutcomeInvalid(
            "financial outcome retention/horizon differs from executed request"
        )
    return metadata


def validate_financial_profile(metadata, source):
    order = metadata.get("engine_id") == "native_currency_order_events_v1"
    if order != (source.profile == "order_linear_position_episode_v1"):
        raise OutcomeInvalid(
            "financial result route differs from retained native execution profile"
        )


def validate_financial_units(metadata, pages, currency):
    actual = pages.rows("account.plan_currencies")
    declared = metadata.get("currency_units")
    if type(declared) is not tuple or len(declared) != len(actual):
        raise OutcomeInvalid("complete declared financial currency units required")
    for row, value in zip(actual, declared, strict=True):
        if (
            type(value) is not tuple
            or len(value) != 3
            or type(value[0]) is not int
            or value[0] != row["currency"]
            or value[2] != _ROUNDS[row["rounding"]]
            or _fraction(value[1], "reported currency quantum")
            != _fraction(row["quantum"], "native currency quantum")
        ):
            raise OutcomeInvalid(
                "reported and native financial currency units disagree"
            )
    if metadata.get("reporting_numeraire") != f"currency:{currency}":
        raise OutcomeInvalid(
            "financial outcome reporting currency differs from actual native currency"
        )
    actual = pages.rows("account.plan_instruments")
    declared = metadata.get("instrument_units")
    if type(declared) is not tuple or len(declared) != len(actual):
        raise OutcomeInvalid("complete declared financial instrument units required")
    for row, value in zip(actual, declared, strict=True):
        if (
            type(value) is not tuple
            or len(value) != 6
            or type(value[0]) is not int
            or type(value[1]) is not int
            or value[:2] != (row["instrument"], row["settlement"])
            or value[4:] != (_PRODUCTS[row["product"]], _DOMAINS[row["price_domain"]])
            or _fraction(value[2], "reported quantity quantum")
            != _fraction(row["quantity_quantum"], "native quantity quantum")
            or _fraction(value[3], "reported multiplier")
            != _fraction(row["multiplier"], "native multiplier")
        ):
            raise OutcomeInvalid(
                "reported and native financial instrument units disagree"
            )


def build_financial_outcome_source(
    result,
    *,
    maximum_pages=DEFAULT_PAGES,
    maximum_rows=DEFAULT_ROWS,
    maximum_bytes=DEFAULT_BYTES,
):
    """Read bounded committed facts once; never execute or reconstruct an account."""
    metadata = getattr(result, "metadata", None)
    from .financial_hedge import CAPABILITY as HEDGE_CAPABILITY

    if isinstance(metadata, Mapping) and HEDGE_CAPABILITY in metadata.get(
        "financial_transport_capabilities", ()
    ):
        raise OutcomeUnavailable("one-way episode reduction does not support physical hedge positions")
    binding = (
        executed_financial_binding(metadata)
        if isinstance(metadata, Mapping)
        else None
    )
    limits = maximum_pages, maximum_rows, maximum_bytes
    _limits(limits)
    if maximum_pages < 2:
        raise OutcomeUnavailable(
            "financial outcomes require two bounded fact-reading passes"
        )
    if (
        isinstance(metadata, Mapping)
        and type(metadata.get("carry_schema")) is int
        and metadata["carry_schema"] == 1
        and is_executed_financial_binding(binding)
    ):
        binding.validate()
        header = _decode(binding.audit_header_json)
        if header["sections"].get("carry.entitlements", 0) or header["sections"].get(
            "carry.funding_payments", 0
        ):
            from .financial_funded_outcome_source import (
                build_funded_financial_outcome_source,
            )

            return build_funded_financial_outcome_source(result, binding, limits=limits)
    metadata = validate_financial_result(result, binding)
    reader = getattr(result.native, "financial_audit_page_v1", None)
    if not callable(reader):
        raise OutcomeUnavailable(
            "financial audit page authority is not retained by native owner"
        )
    pages = collect_financial_audit_pages(
        _decode(binding.audit_header_json),
        reader,
        maximum_pages=maximum_pages // 2,
        maximum_rows=maximum_rows,
        maximum_bytes=maximum_bytes,
    )
    currencies = pages.rows("account.plan_currencies")
    if len(currencies) != 1:
        raise OutcomeUnavailable(
            "financial outcomes need recorded conversion authority for multiple currencies"
        )
    currency = currencies[0]["currency"]
    validate_financial_units(metadata, pages, currency)
    source = FinancialOutcomeSourceV1(
        binding=binding, pages=pages, currency_id=currency, limits=limits
    )
    validate_financial_profile(metadata, source)
    if any(row["kind"] == "Correction" for row in source.pages.rows("account.operations")):
        from .financial_revision_source import build_revision_source
        return build_revision_source(result, source)
    return source


def validate_financial_facts(result, source):
    """Owner IDs are not a replacement for complete retained-fact identity."""
    reader = getattr(result.native, "financial_audit_page_v1", None)
    if not callable(reader):
        raise OutcomeUnavailable(
            "financial source lacks its native retained-fact reader"
        )
    current = collect_financial_audit_pages(
        _decode(source.binding.audit_header_json),
        reader,
        maximum_pages=source.limits[0] // 2,
        maximum_rows=source.limits[1],
        maximum_bytes=source.limits[2],
    )
    if current.identity != source.pages.identity:
        raise OutcomeInvalid(
            "native financial retained facts differ from bound source content"
        )
