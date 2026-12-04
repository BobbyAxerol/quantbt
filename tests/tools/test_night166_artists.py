from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.viz.domain_types import DomainPanel,DomainSeries
from tools.q121_runtime.night166_artists import validate_numeric_artists


def fixture():
    data,reference=object(),object()
    series=DomainSeries('value','Retained NAV',np.array([0,1]),np.array([1.,.9]),'fraction')
    panel=DomainPanel('0:dd','Investment drawdown','fraction',(series,))
    def line(transform,x,y):
        return SimpleNamespace(get_transform=lambda:transform,get_xdata=lambda:x,get_ydata=lambda:y)
    actual=line(data,[0,1],[1.,.9]); zero=line(reference,[0,1],[0,0])
    axis=SimpleNamespace(lines=[actual,zero],transData=data,get_yaxis_transform=lambda:reference)
    return axis,panel,line,actual,zero


def test_zero_reference_is_not_an_extra_data_series():
    axis,panel,*_=fixture()
    assert validate_numeric_artists(axis,panel)==1


@pytest.mark.parametrize('mutation',('data_value','data_time','reference_value','reference_time','transform','extra','missing'))
def test_reference_classification_never_hides_bad_data_or_unknown_artist(mutation):
    axis,panel,line,actual,zero=fixture()
    if mutation=='data_value': actual.get_ydata=lambda:[1.,.8]
    elif mutation=='data_time': actual.get_xdata=lambda:[0,2]
    elif mutation=='reference_value': zero.get_ydata=lambda:[1,1]
    elif mutation=='reference_time': zero.get_xdata=lambda:[0,2]
    elif mutation=='transform': zero.get_transform=lambda:object()
    elif mutation=='extra': axis.lines.append(line(axis.transData,[0,1],[1.,.9]))
    else: axis.lines.remove(actual)
    with pytest.raises((AssertionError,ValueError)):
        validate_numeric_artists(axis,panel)
