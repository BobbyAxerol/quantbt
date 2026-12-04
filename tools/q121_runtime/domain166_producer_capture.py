"""One save-first public invocation with durable debit and independent cold proof."""
from dataclasses import fields
import traceback

import pandas as pd

from .domain166_producer_inputs import CASES
from .domain166_result_transport import retain_result,read_result
from .runtime_installed import save


def produce(case,folder,*,identity,oracle):
    name = case.inputs.get("name")
    if name not in CASES or not callable(case.call) or not callable(oracle):
        raise ValueError("registered public case and independent oracle required")
    folder.mkdir(parents=True,exist_ok=False)
    frozen = save(folder/"inputs.json",case.inputs)
    save(folder/"financial-intent.json",dict(name=name,input_sha256=frozen["sha256"],identity=identity,
        public_financial_invocations=1,native_session_count=None,automatic_retry=False))
    try:
        result = case.call()
    except BaseException as error:
        save(folder/"exception.json",dict(status="FAIL_RETAINED",type=type(error).__qualname__,message=str(error),
            traceback=traceback.format_exception(type(error),error,error.__traceback__),
            public_financial_invocations=1,complete_result_available=False))
        raise
    archive = retain_result(folder,"result",result)
    save(folder/"capture.json",archive)
    cold = read_result(folder,"result",manifest_sha256=archive["manifest_sha256"])
    # Wire identity/custody is verified by the closed reader, not a new graph-ID hash.
    original_proof,cold_proof = oracle(name,result,case.inputs),oracle(name,cold,case.inputs)
    if original_proof != cold_proof:
        raise ValueError("original and retained public financial oracle differ")
    if type(result) is not type(cold) or [f.name for f in fields(result)] != [f.name for f in fields(cold)]:
        raise ValueError("complete public result field/type identity mismatch")
    for field in fields(result):
        before,after = getattr(result,field.name),getattr(cold,field.name)
        if isinstance(before,pd.DataFrame): pd.testing.assert_frame_equal(before,after,check_exact=True)
        elif isinstance(before,pd.Series): pd.testing.assert_series_equal(before,after,check_exact=True)
    original_value = result.equity.iloc[0]
    cold.equity.iloc[0] = original_value+1.
    again = read_result(folder,"result",manifest_sha256=archive["manifest_sha256"])
    if result.equity.iloc[0] != original_value or again.equity.iloc[0] != original_value:
        raise ValueError("decoded public result mutable state escaped its independent owner")
    value = dict(status="PASS_PUBLIC_PRODUCER_FULL_CAPTURE_ACCOUNTING_AND_COLD_OWNERSHIP",name=name,
        public_financial_invocations=1,native_session_count=None,oracle=original_proof,
        input_sha256=frozen["sha256"],manifest_sha256=archive["manifest_sha256"],
        raw_bytes=archive["raw_bytes"],packed_bytes=archive["packed_bytes"],identity=identity,
        all_dataframe_series_fields_exact=True,fresh_decode_equity_ownership=True,
        figures=0,installed_core_proof=False,venue_calibration=False)
    save(folder/"result.json",value)
    return value
