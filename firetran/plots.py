"""
Step 5: paired plots, with the rules of the FIRETRAN protocol (protocol.py).

A plot is one Sentinel-2 pixel of the fire grid (10 m, aligned with Sentinel-2) with its
3 x 3 window. Rules of the FIRETRAN protocol (all in protocol.py):

  all plots      in the burned area or the 500 m buffer around it; at least 8 of the 9
                 pixels in the pre-fire HFT of the plot and in the land-cover mask; more
                 than 20 m from the perimeter
  burned plots   the whole window burned (RBR >= 0.105), the plot at high severity
                 (RBR >= 0.355)
  control plots  the whole window unburned (RBR < 0.105), outside the perimeter, in the
                 buffer; unburned islands inside the fire do not count as outside
  selection      only HFTs with candidates inside and outside; as many burned as control
                 plots in each HFT (pairs)

Optional filters, not in the protocol: maximum slope and areas burned in the 20 years
before the fire (MODIS MCD64A1).

In each HFT the burned plots are drawn at random among the candidates (with a fixed seed
for each fire, so the same fire always gives the same plots), keeping the minimum
distance between any two plots. Each burned plot gets the control plot of the same HFT
most similar in topography (elevation, slope and, on slopes, aspect), with a small
preference for the nearest ones. The first `plots_per_hft` pairs of each HFT are the
plots; the next `reserves_per_hft`, the reserves.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np

from . import protocol as P

GEO_WEIGHT_PER_KM = 0.25        # 4 km of distance weigh as much as 1 SD of topography
ASPECT_MIN_SLOPE = 5.0          # below this slope (°) the aspect does not count


def edge_distances(inside, inside_filled, res=P.PIXEL_SIZE_M):
    """(distance of each burned pixel to the edge of the burned area, including the edges
    of unburned islands; distance of each pixel outside the fire to its outer edge), in m,
    from the pixel centre to the edge (half a pixel less than between centres)."""
    from scipy import ndimage
    d_in = np.maximum(ndimage.distance_transform_edt(inside) * res - res / 2, 0)
    d_out = np.maximum(ndimage.distance_transform_edt(~inside_filled) * res - res / 2, 0)
    return d_in, d_out


def candidates(cls, rbr, inside, inside_filled, mask, hft, slope=None, reburn=None,
               max_slope=None, exclude_reburns=False, res=P.PIXEL_SIZE_M):
    """(burned, control, plot HFT, distance to the edge in m): candidate plot pixels with
    the rules of the protocol (see protocol.py), and the HFT each one would have."""
    from scipy import ndimage
    k = P.BLOCK_PIXELS

    def window_all(b):                      # the 9 pixels of the window meet b
        return ndimage.minimum_filter(b.astype(np.uint8), size=k, mode='constant', cval=0).astype(bool)

    d_in, d_out = edge_distances(inside, inside_filled, res)
    # 2-3: at least HFT_MIN_SAME of the 9 pixels in the HFT of the centre and in the mask
    h = np.where(mask, hft, 0).astype(np.int16)
    same = np.zeros(h.shape, dtype=np.int16)
    for v in np.unique(h[h > 0]):
        n = np.rint(ndimage.uniform_filter((h == v).astype(np.float32), size=k, mode='constant') * k * k)
        sel = h == v
        same[sel] = n[sel].astype(np.int16)
    ok = (h > 0) & (same >= P.HFT_MIN_SAME)
    # optional filters (not in the protocol)
    if max_slope is not None and slope is not None:
        ok &= window_all(np.isfinite(slope) & (slope <= max_slope))
    if exclude_reburns and reburn is not None:
        ok &= window_all(~reburn)
    burned_px = inside & np.isfinite(rbr) & (cls >= 2)          # burned: RBR >= 0.105
    unburned_px = ~inside_filled & (cls == 1)                   # unburned, outside the fire
    burned = (ok & window_all(burned_px) & (cls == 4)            # 6-7: window burned, plot high
              & (d_in > P.EDGE_MIN_DIST_M))                      # 4: no edges
    control = (ok & window_all(unburned_px)                      # 8: window unburned, outside
               & (d_out > P.EDGE_MIN_DIST_M) & (d_out <= P.PLOT_BUFFER_M))   # 4 and 1/9
    burned &= inside_filled                                      # 1: in the burned area
    dist = np.where(inside_filled, d_in, d_out)
    return burned, control, h, dist


def _seed(code: str) -> int:
    return int(hashlib.sha256(code.encode()).hexdigest()[:8], 16)


def _angle_diff(a, b):
    d = np.abs(a - b) % 360
    return np.minimum(d, 360 - d)


def place(code: str, grid: dict, cls, rbr, inside, inside_filled, mask, hft, topo: dict,
          pairs_per_hft=3, reserves_per_hft=2, min_distance_m=100, max_slope=None,
          exclude_reburns=False) -> dict:
    """The plots of a fire: {'plots': [...], 'summary': [...], 'params': {...}}."""
    from pyproj import Transformer
    res = grid['res']
    elev, slope, aspect = topo['elevation'], topo['slope'], topo['aspect']
    burned_c, control_c, hft, dist_edge = candidates(cls, rbr, inside, inside_filled, mask, hft, slope,
                                                     topo.get('reburn'), max_slope, exclude_reburns, res)
    rng = np.random.default_rng(_seed(code))
    to_ll = Transformer.from_crs(grid['epsg'], 4326, always_xy=True)
    xs = lambda c: grid['x0'] + (c + 0.5) * res           # noqa: E731
    ys = lambda r: grid['y0'] - (r + 0.5) * res           # noqa: E731
    both = burned_c | control_c
    sd_e = float(np.nanstd(elev[both])) or 1.0
    sd_s = float(np.nanstd(slope[both])) or 1.0
    taken = np.empty((0, 2))
    plots, summary = [], []
    wanted = pairs_per_hft + reserves_per_hft
    for k in range(1, int(hft.max()) + 1):
        br, bc = np.nonzero(burned_c & (hft == k))
        cr, cc = np.nonzero(control_c & (hft == k))
        row = {'hft': k, 'burned_candidates_ha': round(len(br) * res * res / 1e4, 2),
               'control_candidates_ha': round(len(cr) * res * res / 1e4, 2), 'pairs': 0, 'reserves': 0}
        summary.append(row)
        if len(br) == 0 or len(cr) == 0:
            continue
        cx, cy = xs(cc), ys(cr)
        c_free = np.ones(len(cr), bool)
        order = rng.permutation(len(br))
        n = 0
        for i in order:
            if n >= wanted:
                break
            r, c = br[i], bc[i]
            bx, by = xs(c), ys(r)
            if len(taken) and np.min(np.hypot(taken[:, 0] - bx, taken[:, 1] - by)) < min_distance_m:
                continue
            free = c_free.copy()
            if len(taken):
                near = np.min(np.hypot(cx[:, None] - taken[None, :, 0], cy[:, None] - taken[None, :, 1]),
                              axis=1) < min_distance_m
                free &= ~near
            free &= np.hypot(cx - bx, cy - by) >= min_distance_m
            if not free.any():
                continue
            idx = np.nonzero(free)[0]
            e0, s0, a0 = elev[r, c], slope[r, c], aspect[r, c]
            e1, s1, a1 = elev[cr[idx], cc[idx]], slope[cr[idx], cc[idx]], aspect[cr[idx], cc[idx]]
            steep = (s0 >= ASPECT_MIN_SLOPE) & (s1 >= ASPECT_MIN_SLOPE)
            d_km = np.hypot(cx[idx] - bx, cy[idx] - by) / 1000
            score = (np.abs(e1 - e0) / sd_e + np.abs(s1 - s0) / sd_s
                     + np.where(steep, _angle_diff(a1, a0) / 90.0, 0.0) + GEO_WEIGHT_PER_KM * d_km)
            j = idx[int(np.nanargmin(score))]
            c_free[j] = False
            n += 1
            reserve = n > pairs_per_hft
            row['reserves' if reserve else 'pairs'] += 1
            pair_d = float(np.hypot(cx[j] - bx, cy[j] - by))
            for inside_flag, rr, ccol, x, y in ((True, r, c, bx, by), (False, cr[j], cc[j], cx[j], cy[j])):
                lon, lat = to_ll.transform(x, y)
                plots.append({
                    'code': P.plot_code(code, k, inside_flag, n),
                    'pair': P.plot_code(code, k, True, n).replace('-IN-', '-'),
                    'hft': k, 'role': 'burned' if inside_flag else 'control', 'number': n,
                    'reserve': reserve, 'x': round(float(x), 1), 'y': round(float(y), 1),
                    'lon': round(float(lon), 6), 'lat': round(float(lat), 6),
                    'epsg': grid['epsg'], 'row': int(rr), 'col': int(ccol),
                    'severity': 'high' if inside_flag else 'unburned',
                    'rbr': None if not np.isfinite(rbr[rr, ccol]) else round(float(rbr[rr, ccol]), 3),
                    'elevation_m': round(float(elev[rr, ccol]), 1),
                    'slope_deg': round(float(slope[rr, ccol]), 1),
                    'aspect_deg': round(float(aspect[rr, ccol]), 0),
                    'dist_edge_m': round(float(dist_edge[rr, ccol])),
                    'pair_distance_m': round(pair_d),
                })
            taken = np.vstack([taken, [[bx, by], [cx[j], cy[j]]]])
    params = {'protocol_version': P.PROTOCOL_VERSION, 'pairs_per_hft': pairs_per_hft,
              'reserves_per_hft': reserves_per_hft, 'min_distance_m': min_distance_m,
              'max_slope_deg': max_slope, 'exclude_reburns': exclude_reburns,
              'block_pixels': P.BLOCK_PIXELS, 'hft_min_same': P.HFT_MIN_SAME,
              'rbr_high_min': P.RBR_MODERATE_MAX, 'rbr_unburned_max': P.RBR_UNBURNED_MAX,
              'edge_min_dist_m': P.EDGE_MIN_DIST_M, 'buffer_m': P.PLOT_BUFFER_M,
              'seed': _seed(code), 'created': dt.datetime.now().isoformat(timespec='seconds')}
    return {'plots': plots, 'summary': summary, 'params': params}


FIELDS = ['code', 'pair', 'hft', 'role', 'number', 'reserve', 'x', 'y', 'epsg', 'lon', 'lat', 'severity',
          'rbr', 'elevation_m', 'slope_deg', 'aspect_deg', 'dist_edge_m', 'pair_distance_m']


def save(out_dir, result: dict):
    out = Path(out_dir)
    (out / 'plots.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    with open(out / 'plots.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
        w.writeheader()
        w.writerows(result['plots'])


def load(out_dir):
    f = Path(out_dir) / 'plots.json'
    if not f.exists():
        return None
    return json.loads(f.read_text(encoding='utf-8'))
