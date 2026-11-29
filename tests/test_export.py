import io
import xml.etree.ElementTree as ET

from firetran import export
from firetran.fieldsheets import JpegPdf

GRID = {'epsg': 32630, 'x0': 440000, 'y0': 4080000, 'width': 100, 'height': 100, 'res': 10}
PLOTS = [
    {'code': 'FT-XX-T2020-H01-IN-01', 'pair': 'FT-XX-T2020-H01-01', 'hft': 1, 'role': 'burned', 'number': 1,
     'reserve': False, 'x': 440055.0, 'y': 4079945.0, 'epsg': 32630, 'lon': -3.67, 'lat': 36.86, 'severity': 'high',
     'rbr': 0.5, 'elevation_m': 900.0, 'slope_deg': 20.0, 'aspect_deg': 180.0, 'dist_edge_m': 55,
     'pair_distance_m': 300},
    {'code': 'FT-XX-T2020-H01-OUT-01', 'pair': 'FT-XX-T2020-H01-01', 'hft': 1, 'role': 'control', 'number': 1,
     'reserve': False, 'x': 440355.0, 'y': 4079945.0, 'epsg': 32630, 'lon': -3.6667, 'lat': 36.86,
     'severity': 'unburned', 'rbr': 0.01, 'elevation_m': 910.0, 'slope_deg': 22.0, 'aspect_deg': 170.0,
     'dist_edge_m': 120, 'pair_distance_m': 300},
]


def test_dms_and_bearing():
    assert export.dms(36.905966, 'N', 'S') == '36°54\'21.5"N'
    assert export.dms(-3.574445, 'E', 'W') == '3°34\'28.0"W'
    assert round(export.bearing_deg(0, 0, 1, 0)) == 90
    assert round(export.bearing_deg(0, 0, 0, -1)) == 180
    assert export.compass(280) == 'W'


def test_partners():
    p = export.partners(PLOTS)
    assert p['FT-XX-T2020-H01-IN-01']['code'] == 'FT-XX-T2020-H01-OUT-01'


def test_gpx_kml_are_valid_xml(tmp_path):
    export.write_gpx(tmp_path / 'a.gpx', PLOTS, 'Test fire')
    export.write_kml(tmp_path / 'a.kml', PLOTS, 'Test fire', GRID)
    g = ET.parse(tmp_path / 'a.gpx').getroot()
    assert len([e for e in g if e.tag.endswith('wpt')]) == 2
    k = ET.parse(tmp_path / 'a.kml').getroot()
    assert len(k.findall('.//{http://www.opengis.net/kml/2.2}Placemark')) == 2


def test_jpeg_pdf(tmp_path):
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (100, 140), 'white').save(buf, 'JPEG')
    pdf = JpegPdf(tmp_path / 'x.pdf', 'Test (1)')
    pdf.add_page(buf.getvalue(), 100, 140)
    pdf.add_page(buf.getvalue(), 100, 140)
    pdf.close()
    data = (tmp_path / 'x.pdf').read_bytes()
    assert data.startswith(b'%PDF-1.4') and data.rstrip().endswith(b'%%EOF')
    assert b'/Count 2' in data
