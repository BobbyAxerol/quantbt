"""Views over actual physical-account results; never executes financial work."""
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True, kw_only=True)
class StrategyMarginAccountV1:
    account_id: str
    mode: str
    strategy_ids: tuple[str, ...]
    initial_capital: float
    result: object


@dataclass(frozen=True, slots=True, kw_only=True)
class StrategyMarginResultV1:
    accounts: tuple[StrategyMarginAccountV1, ...]
    metadata: dict

    def equity_comparison(self):
        """Isolated sum is labelled as such; cross is its actual pooled owner."""
        columns = {}
        isolated = []
        for account in self.accounts:
            equity = account.result.equity
            if not isinstance(equity, pd.Series) or not equity.index.is_unique:
                raise ValueError('actual unique account equity clocks required')
            if columns and not equity.index.equals(next(iter(columns.values())).index):
                raise ValueError('physical account equity clocks must agree')
            columns[account.account_id] = equity.copy()
            if account.mode == 'isolated':
                isolated.append(equity)
        if isolated:
            columns['isolated_total'] = pd.concat(isolated, axis=1).sum(axis=1, skipna=False)
        return pd.DataFrame(columns)

    def summary(self):
        from ..metrics.reporting.completed_outcomes import completed_outcome_metrics
        rows = []
        for account in self.accounts:
            result = account.result
            rows.append(dict(account_id=account.account_id, mode=account.mode,
                strategy_ids=list(account.strategy_ids), initial_capital=account.initial_capital,
                final_equity=float(result.equity.iloc[-1]), liquidated=bool(result.liquidated),
                fill_count=len(result.fills),
                fees=float(result.fees.sum()), funding=float(result.funding.sum()),
                outcomes=completed_outcome_metrics(result)))
        panel = self.equity_comparison()
        return dict(schema='quantbt.strategy-margin-result.v1',
            physical_accounts=rows, final_equity={c: float(panel[c].iloc[-1]) for c in panel},
            provenance=dict(self.metadata),
            outcome_reduction='per_actual_account_no_averaged_or_equity_inferred_winrate')
