"""A restored prepared view must observe subsequent writes to owner history."""
from types import SimpleNamespace
import numpy as np
from quantbt.backends.native_bar_controller import _Inputs
from quantbt.backends.native_bar_controller_restore import _join_restored_paths


def test_restored_path_view_shares_history_while_preserving_immutable_market():
    market=object();old=np.zeros(2)
    inputs=_Inputs(market,None,None,None,None,dict(equity_path=old))
    owner=SimpleNamespace(equity_path=np.array([1000.,999.]))
    joined=_join_restored_paths(owner,inputs)
    assert joined.market is market and inputs.paths['equity_path'] is old
    assert joined.paths['equity_path'] is owner.equity_path
    owner.equity_path[1]=998.
    assert joined.paths['equity_path'].tolist()==[1000.,998.]
    assert old.tolist()==[0.,0.]
