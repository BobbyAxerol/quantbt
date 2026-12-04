"""Financial selection completion rights, independent of optional meta learning."""
import time


class FinancialCausalDeadlineV1:
    def __init__(self):
        self._fold_id = self._started = None
        self.records = []

    def begin(self,fold):
        self._fold_id,self._started = fold.fold_id,time.monotonic()

    def seal(self,fold):
        if self._fold_id != fold.fold_id or self._started is None:
            raise RuntimeError("FINANCIAL_WFO_CLOCK: missing matching search start")
        elapsed = time.monotonic()-self._started
        if not 0 <= elapsed < float("inf"):
            raise ValueError("FINANCIAL_WFO_CLOCK: invalid monotonic elapsed time")
        cutoff = fold.train_index[-1].as_unit("ns").value
        first = fold.test_index[0].as_unit("ns").value
        completed = cutoff+int(elapsed*1_000_000_000)
        record = dict(fold_id=int(fold.fold_id),cutoff_ns=cutoff,
            completed_at_ns=completed,first_permitted_action_ns=first,
            clock_policy="MEASURED_DURATION_HISTORICAL_REPLAY_NOT_OBSERVED_LIVE")
        self.records.append(record)
        self._fold_id = self._started = None
        if completed >= first:
            raise ValueError("FINANCIAL_WFO_CLOCK: selection completed too late; no backdating or horizon shift")
        return record
