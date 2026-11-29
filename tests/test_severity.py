import datetime as dt

import numpy as np
from shapely.geometry import box

from firetran import severity as sev


def test_windows():
    w = sev.windows('2022-09-08', '2022-09-15')
    assert w == (dt.date(2022, 7, 10), dt.date(2022, 9, 7),
                 dt.date(2022, 10, 6), dt.date(2022, 10, 31))
    # end before start: the start is used
    assert sev.windows('2022-09-08', '2022-09-01')[2] == dt.date(2022, 9, 29)


def test_classify():
    rbr = np.array([0.0, 0.15, 0.3, 0.5, 0.5, np.nan], dtype='float32')
    pre = np.array([0.5, 0.5, 0.5, 0.5, 0.05, 0.5], dtype='float32')
    assert sev.classify(rbr, pre).tolist() == [1, 2, 3, 4, 0, 0]


def test_grid_aligned_to_s2_and_inside():
    perim = box(-3.60, 36.86, -3.58, 36.88)
    g = sev.grid_for(perim)
    assert g['epsg'] == 32630
    assert g['x0'] % 10 == 0 and g['y0'] % 10 == 0
    inside = sev.rasterize_inside(perim, g)
    ha = inside.sum() * 0.01
    assert 300 < ha < 500          # about 1.8 km x 2.2 km
    assert not inside[0].any() and not inside[:, 0].any()   # buffer around it


def test_summarise():
    cls = np.array([[4, 4, 1], [0, 3, 1]], dtype='uint8')
    inside = np.array([[True, True, False], [True, True, False]])
    s = sev.summarise(cls, inside, 100)          # 1 ha pixels
    assert s['inside_ha']['High'] == 2
    assert s['inside_ha']['Moderate'] == 1
    assert s['inside_ha']['Not evaluated'] == 1
    assert s['perimeter_ha'] == 4
    assert s['outside_ha']['Unburned'] == 2
