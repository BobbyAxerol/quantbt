"""Explicit immutable qualification generations; never reuse held outputs."""
from dataclasses import dataclass
import os

ENV = "Q121_RISK_PRICE_QUALIFICATION"


@dataclass(frozen=True)
class QualificationContext:
    key: str
    lane: str
    prefix: str
    admission: str


def resolve(value=None):
    key = "risk-price-v1" if value is None else value
    if key == "risk-price-v1":
        return QualificationContext(key, "risk-price-native", "risk-price",
            "U04_RISK_PRICE_NATIVE_ADMISSION.md")
    if key == "carry-price-fee-v1":
        return QualificationContext(key, "carry-price-fee-native", "carry-price-fee",
            "U04_CARRY_PRICE_FEE_NATIVE_ADMISSION.md")
    raise ValueError("unregistered risk-price qualification context")


def child_context(context):
    return {ENV: context.key}


CONTEXT = resolve(os.environ.get(ENV))
