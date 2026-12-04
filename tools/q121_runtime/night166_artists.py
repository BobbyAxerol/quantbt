"""Independent cold checks for data artists and explicit zero reference lines."""
import numpy as np


def validate_numeric_artists(axis,panel):
    data=[line for line in axis.lines if line.get_transform() is axis.transData]
    reference=[line for line in axis.lines if line.get_transform() is not axis.transData]
    absolute=panel.key=='equity' or panel.key.endswith((':unit',':physical'))
    if len(data)!=len(panel.series) or len(reference)!=(0 if absolute else 1):
        raise ValueError('N03_UNEXPECTED_DATA_OR_REFERENCE_ARTIST_COUNT')
    for line in reference:
        if line.get_transform() is not axis.get_yaxis_transform():
            raise ValueError('N03_REFERENCE_TRANSFORM_DIFFERS')
        np.testing.assert_array_equal(line.get_xdata(),[0,1])
        np.testing.assert_array_equal(line.get_ydata(),[0,0])
    all_times=np.unique(np.concatenate([s.x for s in panel.series]))
    relative=int(all_times[-1])-int(all_times[0])<=2**53
    for line,source in zip(data,panel.series,strict=True):
        expected=(source.x-int(all_times[0]) if relative else np.searchsorted(all_times,source.x))
        np.testing.assert_array_equal(line.get_xdata(),expected)
        np.testing.assert_array_equal(line.get_ydata(),np.where(source.valid,source.y,np.nan))
    return len(data)
