"""Typed financial windows for the shared WFO execution adapter.

This module plans inputs only. Original native financial sessions execute each
independent diagnostic or one final continuous account through the shared owner.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Mapping

import numpy as np
import pandas as pd

from .contracts._shared import content_digest, require_digest
from .core.financial_wfo import (
    FinancialWfoBuildRequestV1, FinancialWfoPeriodV1, FinancialWfoPolicyV1, FinancialWfoProviderV1,
)
from .wfo_execution import WfoExecutionWindow, _assembly_index, _assembly_params


@dataclass(frozen=True, eq=False, kw_only=True)
class FinancialWfoWindowV1(WfoExecutionWindow):
    provider: FinancialWfoProviderV1
    params: Mapping
    source_signature: str
    interval_ns: int
    schema: str = field(default="financial-wfo-window-v1", init=False)

    def __post_init__(self):
        if self.route != "event_driven" or type(self.provider) is not FinancialWfoProviderV1:
            raise TypeError("financial WFO requires its typed provider and explicit event execution route")
        if self.intent is not None or self.session is not None or self.commands or self.strategy_factory is not None:
            raise ValueError("financial WFO cannot mix legacy intent/commands/callback inputs")
        if self.multi_tp is not None:
            raise ValueError("financial WFO cannot consume an intrabar multi_tp plan")
        if self.callback_activation is not None:
            raise NotImplementedError(
                "FINANCIAL_WFO_CALLBACK_ACTIVATION_UNSUPPORTED: the financial deadline contract "
                "cannot consume a bar/callback activation plan"
            )
        if not isinstance(self.params, Mapping):
            raise TypeError("financial WFO parameters must be explicit")
        if type(self.interval_ns) is not int or self.interval_ns <= 0:
            raise ValueError("financial WFO observation interval must be an exact positive integer")
        require_digest(self.source_signature, "source_signature")
        index = _assembly_index(self.index)
        if str(index.tz) != "UTC" or not len(index):
            raise ValueError("financial WFO requires a nonempty exact UTC observation calendar")
        values = index.as_unit("ns").asi8
        if len(values) > 1 and np.any(np.diff(values) != self.interval_ns):
            raise ValueError("financial WFO scheduling calendar cannot contain missing decision intervals")
        parts = tuple(self.parts)
        for child in parts:
            if (type(child) is not type(self) or child.provider is not self.provider
                    or child.interval_ns != self.interval_ns or child.parts
                    or np.any(index.get_indexer(child.index) < 0)):
                raise ValueError("continuous financial WFO needs one shared immutable provider/source and flat policy list")
        if parts and self.source_signature != content_digest([child.source_signature for child in parts]):
            raise ValueError("final financial source binding must retain each authorized window signature")
        object.__setattr__(self, "index", index)
        object.__setattr__(self, "params", _assembly_params(self.params))
        object.__setattr__(self, "parts", parts)

    @property
    def period(self):
        first, last = int(self.index[0].value), int(self.index[-1].value)
        return FinancialWfoPeriodV1(opening_at_ns=first-self.interval_ns,
            closing_at_ns=last, interval_ns=self.interval_ns, first_action_at_ns=first)

    def slice(self, index):
        if self.parts:
            raise ValueError("a sealed continuous financial account is not a diagnostic slice")
        if not isinstance(index, pd.DatetimeIndex) or np.any(self.index.get_indexer(index) < 0):
            raise ValueError("financial WFO slice must be covered by its authorized calendar")
        return replace(self, index=index)

    def prepare(self, retention):
        if self.parts:
            policies = tuple(FinancialWfoPolicyV1(period=child.period, params=child.params) for child in self.parts)
            first, last = policies[0].period, policies[-1].period
            period = FinancialWfoPeriodV1(opening_at_ns=first.opening_at_ns,
                closing_at_ns=last.closing_at_ns, interval_ns=self.interval_ns,
                first_action_at_ns=first.first_action_at_ns)
            role = "continuous_deployment"
        else:
            period, role = self.period, "independent_diagnostic"
            policies = (FinancialWfoPolicyV1(period=period, params=self.params),)
        return self.provider.prepare(FinancialWfoBuildRequestV1(period=period, policies=policies,
            account_role=role, source_signature=self.source_signature,
            economics_id=self.provider.economics_id, retention=retention))


def stitch_financial_windows(windows, index):
    windows = tuple(windows)
    if not windows or any(type(window) is not FinancialWfoWindowV1 for window in windows):
        raise TypeError("financial WFO cannot stitch ordinary windows or financial results")
    previous = None
    for window in windows:
        period = window.period
        if previous is not None and previous.closing_at_ns != period.opening_at_ns:
            raise ValueError("financial deployment must preserve continuous account boundaries")
        previous = period
    first = windows[0]
    return replace(first, index=index, params={}, parts=windows,
        source_signature=content_digest([window.source_signature for window in windows]))
