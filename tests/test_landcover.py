import numpy as np

from firetran import geotiff
from firetran import landcover as lc
from firetran import protocol as P


def test_editions_before_the_fire():
    assert lc.corine_edition(2022) == (2018, None)
    assert lc.corine_edition(2018)[0] == 2012
    assert lc.corine_edition(1985)[1]                      # warning
    assert lc.worldcover_edition(2022) == (2021, None)
    assert lc.worldcover_edition(2021) == (2020, None)
    assert lc.worldcover_edition(2019)[1]                  # map after the fire


def test_build_and_summary():
    codes = np.array([[312, 211, np.nan], [323, 312, 523]], dtype='float32')
    inside = np.array([[True, True, True], [False, False, False]])
    sev = np.array([[4, 4, 0], [1, 1, 1]], dtype='uint8')
    mask = lc.build(codes, [312, 323])
    assert mask.tolist() == [[True, False, False], [True, True, False]]
    s = lc.summarise(mask, codes, inside, sev, res=100)     # 1 ha pixels
    assert s['mask_inside_ha'] == 1 and s['mask_outside_ha'] == 2
    assert s['high_ha'] == 2 and s['high_in_mask_ha'] == 1
    assert s['unburned_outside_in_mask_ha'] == 2
    assert s['no_data_inside_ha'] == 1


def test_default_classes():
    labels = {str(k): v for k, v in lc.CORINE_CLASSES.items()}
    assert lc.default_classes('corine', labels) == list(lc.CORINE_DEFAULT)
    assert lc.default_classes('upload', {'0': 'Value 0', '1': 'Value 1'}) == []
    assert lc.default_classes('upload', {'1': 'Inside the polygons'}) == [1]


def _lzw_encode(data: bytes) -> bytes:
    """Minimal TIFF LZW encoder (for the test only)."""
    table = {bytes([i]): i for i in range(256)}
    nxt, width, bits, nbits = 258, 9, 0, 0
    out = bytearray()

    def put(code):
        nonlocal bits, nbits
        bits = (bits << width) | code
        nbits += width
        while nbits >= 8:
            out.append((bits >> (nbits - 8)) & 0xFF)
            nbits -= 8

    put(256)
    w = b''
    for b in data:
        wc = w + bytes([b])
        if wc in table:
            w = wc
            continue
        put(table[w])
        table[wc] = nxt
        nxt += 1
        if nxt >= (1 << width) and width < 12:
            width += 1
        if nxt >= 4094:
            put(256)
            table = {bytes([i]): i for i in range(256)}
            nxt, width = 258, 9
        w = bytes([b])
    if w:
        put(table[w])
    put(257)
    if nbits:
        out.append((bits << (8 - nbits)) & 0xFF)
    return bytes(out)


def test_lzw_decode_roundtrip():
    rng = np.random.default_rng(1)
    data = bytes(rng.integers(0, 3, 20000, dtype=np.uint8)) + b'abcabcabc' * 500
    assert geotiff.lzw_decode(_lzw_encode(data)) == data


def test_land_cover_options():
    assert list(P.LAND_COVER_OPTIONS) == ['upload', 'corine', 'worldcover']
    assert P.Project.from_dict({'mask': 'none'}).mask == ''
