"""Save-first dispatch chronology and fail custody, using only hand-built results."""
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2
from tools.q121_runtime import domain166_producer_capture as capture


def result():
    index = pd.date_range("2025-01-01",periods=3,freq="h",tz="UTC")
    return BacktestResultV2(equity=pd.Series([100.,101.,99.],index=index),
        returns=pd.Series([0.,.01,-2/101],index=index),positions=pd.DataFrame({"Position_X":[0.,1.,0.]},index=index),
        closes=pd.DataFrame({"Close_X":[1.,1.,1.]},index=index),symbols=["X"],initial_capital=100.)


def test_debit_precedes_exactly_one_call_and_capture_precedes_both_oracles(tmp_path):
    folder = tmp_path/"producer"
    calls,checks = [],[]
    original = result()
    def call():
        assert (folder/"inputs.json").is_file() and (folder/"financial-intent.json").is_file()
        assert json.loads((folder/"financial-intent.json").read_bytes())["public_financial_invocations"] == 1
        calls.append(1); return original
    def oracle(name,value,inputs):
        assert (folder/"result.json.gz").is_file() and (folder/"capture.json").is_file()
        checks.append(name); return {"equity":list(value.equity)}
    case = SimpleNamespace(call=call,inputs={"name":"intrabar"})
    value = capture.produce(case,folder,identity={"fixture":"hand"},oracle=oracle)
    assert calls == [1] and checks == ["intrabar"]*2
    assert value["public_financial_invocations"] == 1 and value["native_session_count"] is None
    assert value["fresh_decode_equity_ownership"] and original.equity.iloc[0] == 100.
    with pytest.raises(FileExistsError): capture.produce(case,folder,identity={},oracle=oracle)
    assert calls == [1]


def test_original_exception_and_debit_are_preserved_without_retry(tmp_path):
    folder = tmp_path/"producer"; calls = []
    def call(): calls.append(1); raise RuntimeError("fixture failure")
    with pytest.raises(RuntimeError,match="fixture failure"):
        capture.produce(SimpleNamespace(call=call,inputs={"name":"options"}),folder,identity={},oracle=lambda *a:{})
    value = json.loads((folder/"exception.json").read_bytes())
    assert calls == [1] and value["public_financial_invocations"] == 1 and not value["complete_result_available"]
    assert value["message"] == "fixture failure" and value["traceback"]
    assert (folder/"financial-intent.json").is_file() and not (folder/"result.json").exists()


def test_bad_financial_oracle_keeps_complete_saved_result_before_failure(tmp_path):
    folder = tmp_path/"producer"
    def reject(*args): raise ValueError("bad money")
    with pytest.raises(ValueError,match="bad money"):
        capture.produce(SimpleNamespace(call=result,inputs={"name":"intrabar"}),folder,identity={},oracle=reject)
    assert (folder/"result.json.gz").is_file() and (folder/"result-manifest.json").is_file()
    assert not (folder/"result.json").exists()


def test_decoded_financial_oracle_must_match_original(tmp_path):
    calls = []
    def mismatch(*args): calls.append(1); return {"ordinal":len(calls)}
    with pytest.raises(ValueError,match="oracle differ"):
        capture.produce(SimpleNamespace(call=result,inputs={"name":"intrabar"}),tmp_path/"producer",
                        identity={},oracle=mismatch)


def test_unknown_case_never_calls_finance_or_creates_output(tmp_path):
    folder = tmp_path/"producer"
    with pytest.raises(ValueError,match="registered"):
        capture.produce(SimpleNamespace(call=lambda:None,inputs={"name":"study"}),folder,identity={},oracle=lambda *a:{})
    assert not folder.exists()
