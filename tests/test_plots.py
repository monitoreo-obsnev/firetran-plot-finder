import numpy as np

from firetran import plots
from firetran import protocol as P

GRID = {'epsg': 32630, 'x0': 440000, 'y0': 4080000, 'width': 120, 'height': 60, 'res': 10}


def synthetic():
    h, w = GRID['height'], GRID['width']
    rows, cols = np.mgrid[0:h, 0:w]
    inside = cols < 40
    filled = inside.copy()
    rbr = np.where(inside, 0.5, 0.02).astype('float32')
    cls = np.where(inside, 4, 1).astype('uint8')
    hft = np.where(rows < 30, 1, 2).astype('uint8')
    mask = np.ones((h, w), bool)
    topo = {'elevation': (1000 + rows * 2.0).astype('float32'), 'slope': np.full((h, w), 15.0, 'float32'),
            'aspect': np.full((h, w), 180.0, 'float32'), 'reburn': np.zeros((h, w), bool)}
    return cls, rbr, inside, filled, mask, hft, topo


def test_edges_and_buffer():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    b, c, h, d = plots.candidates(cls, rbr, inside, filled, mask, hft)
    # burned plots more than 20 m inside the edge (the edge is at x = 400 m; the centre of
    # column 37 is at 375 m, 25 m from it; that of column 38, at 15 m)
    assert b[15, 37] and not b[15, 38]
    # controls more than 20 m outside the edge (column 42: 25 m) and at most 500 m
    assert not c[15, 41] and c[15, 42]
    assert c[15, 89] and not c[15, 90]          # centres at 495 m and 505 m
    assert (d[c] > P.EDGE_MIN_DIST_M).all() and (d[c] <= P.PLOT_BUFFER_M).all()
    assert not c[:, 40 + P.PLOT_BUFFER_M // 10 + 1:].any()


def test_hft_8_of_9():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    hft[10, 10] = 2                            # 1 pixel of another HFT: 8 of 9 -> still a candidate
    b, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft)
    assert b[11, 11]
    hft[12, 12] = 2                            # 2 pixels: 7 of 9 -> not a candidate
    b, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft)
    assert not b[11, 11]
    mask2 = mask.copy()
    mask2[20, 20] = mask2[22, 22] = False      # 2 pixels outside the mask -> not a candidate
    b, *_ = plots.candidates(cls, rbr, inside, filled, mask2, hft)
    assert not b[21, 21]


def test_window_burned_and_high():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    cls[20, 20], rbr[20, 20] = 2, 0.15          # a low-severity neighbour: window still burned
    b, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft)
    assert b[21, 21] and not b[20, 20]          # the plot pixel itself must be high severity
    cls[25, 25], rbr[25, 25] = 1, 0.05          # an unburned pixel spoils its window
    b, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft)
    assert not b[24, 24] and not b[26, 26]


def test_islands_are_not_outside():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    inside[5:25, 5:25] = False                  # an unburned island inside the fire
    cls[5:25, 5:25], rbr[5:25, 5:25] = 1, 0.0
    b, c, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft)
    assert not c[5:25, 5:25].any()              # no controls in the island
    assert not b[5:25, 5:25].any()
    assert not b[15, 26] and b[15, 30]          # burned plots keep 20 m from the island edge too


def test_place_pairs():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    r = plots.place('FT-XX-Test2020', GRID, cls, rbr, inside, filled, mask, hft, topo, pairs_per_hft=2,
                    reserves_per_hft=1, min_distance_m=50)
    ps = r['plots']
    assert len(ps) == 2 * 3 * 2                 # 2 HFTs x 3 pairs x 2 plots
    for p in ps:
        assert p['x'] % 10 == 5 and p['y'] % 10 == 5
    by_pair = {}
    for p in ps:
        by_pair.setdefault(p['pair'], []).append(p)
    for members in by_pair.values():
        assert {m['role'] for m in members} == {'burned', 'control'}
        assert len({m['hft'] for m in members}) == 1
    xy = np.array([[p['x'], p['y']] for p in ps])
    dd = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1]) + np.eye(len(xy)) * 1e9
    assert dd.min() >= 50
    assert sum(p['reserve'] for p in ps) == 2 * 2
    assert ps[0]['code'] == 'FT-XX-Test2020-H01-IN-01' and ps[1]['code'] == 'FT-XX-Test2020-H01-OUT-01'
    again = plots.place('FT-XX-Test2020', GRID, cls, rbr, inside, filled, mask, hft, topo, pairs_per_hft=2,
                        reserves_per_hft=1, min_distance_m=50)
    assert [p['x'] for p in again['plots']] == [p['x'] for p in ps]


def test_hft_only_inside_gets_no_plots():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    hft[:, 40:][hft[:, 40:] == 2] = 1           # HFT 2 only inside the fire
    r = plots.place('FT-XX-Test2020', GRID, cls, rbr, inside, filled, mask, hft, topo)
    assert {p['hft'] for p in r['plots']} == {1}
    s2 = [s for s in r['summary'] if s['hft'] == 2][0]
    assert s2['pairs'] == 0 and s2['control_candidates_ha'] == 0


def test_optional_filters():
    cls, rbr, inside, filled, mask, hft, topo = synthetic()
    topo['slope'][:, :] = 50
    b, c, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft, topo['slope'], max_slope=35)
    assert not b.any() and not c.any()
    b, c, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft, topo['slope'], max_slope=None)
    assert b.any() and c.any()
    topo['reburn'][:, :] = True
    b, *_ = plots.candidates(cls, rbr, inside, filled, mask, hft, reburn=topo['reburn'], exclude_reburns=True)
    assert not b.any()
