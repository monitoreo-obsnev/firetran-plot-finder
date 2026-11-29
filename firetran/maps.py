"""
The maps of the app (folium/Leaflet), all with the same look: satellite imagery as the base
("Satellite imagery", not selectable: it is the only base), the layer box and a legend box
inside the map with the typeface and colours of the app, no zoom with the mouse wheel (the
page scrolls).

    m = maps.base(bounds)
    maps.overlay(m, 'Burn severity (RBR)', uri, bounds)
    maps.perimeter(m, perimeter_file)
    maps.legend(m, [('Burn severity (RBR)', [maps.swatch('#a50026', 'High'), ...])])
    maps.show(m, bounds, height=480)
"""
from __future__ import annotations

import html
from pathlib import Path

from . import ui

TILES = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'


def _css() -> str:
    f = ui.font_set()
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?{f['google']}&display=swap');
.leaflet-container{{font-family:{f['sans']};}}
.leaflet-control-layers{{border:0!important;border-radius:12px!important;box-shadow:0 2px 12px rgba(35,31,32,.22)!important;
  padding:8px 12px 8px 10px!important;font:13px {f['sans']};color:#231F20;background:rgba(255,255,255,.96)!important}}
.leaflet-control-layers-base,.leaflet-control-layers-separator{{display:none!important}}
.leaflet-control-layers-overlays label{{display:flex;align-items:center;gap:6px;margin:3px 0;cursor:pointer}}
.leaflet-control-layers-overlays input{{accent-color:{ui.UGR_RED};margin:0;width:14px;height:14px}}
.leaflet-control-layers-overlays label > span,.leaflet-control-layers-overlays label > div{{display:flex;align-items:center;gap:6px}}
.leaflet-control-layers::before{{content:'Layers';display:block;font-weight:600;font-size:11px;letter-spacing:.08em;
  text-transform:uppercase;color:#6B6767;margin:0 0 4px 2px}}
.leaflet-bar a{{color:#231F20!important;font-family:{f['sans']}}}
.leaflet-bar{{border:0!important;box-shadow:0 2px 12px rgba(35,31,32,.22)!important;border-radius:10px!important;overflow:hidden}}
.leaflet-control-attribution{{font-size:10px!important;background:rgba(255,255,255,.7)!important}}
.leaflet-control-layers-list{{height:auto!important;max-height:none!important}}
.leaflet-control-layers-scrollbar{{overflow:visible!important;padding-right:0!important}}
.leaflet-control-scale-line{{font:11px {f['sans']};border-color:#231F20;background:rgba(255,255,255,.8)}}
.leaflet-control-scale-line:nth-child(2){{display:none}}
.ft-op{{display:flex;align-items:center;gap:7px;margin:0 0 6px 20px}}
.ft-op input{{-webkit-appearance:none;appearance:none;width:112px;height:14px;margin:0;background:transparent;cursor:pointer}}
.ft-op input::-webkit-slider-runnable-track{{height:3px;border-radius:2px;
  background:linear-gradient(to right,{ui.UGR_RED} var(--v,100%),#DDD7D3 var(--v,100%))}}
.ft-op input::-webkit-slider-thumb{{-webkit-appearance:none;width:12px;height:12px;margin-top:-4.5px;border-radius:50%;
  background:{ui.UGR_RED};border:2px solid #fff;box-shadow:0 0 0 1px rgba(35,31,32,.25)}}
.ft-op input::-moz-range-track{{height:3px;border-radius:2px;background:#DDD7D3}}
.ft-op input::-moz-range-progress{{height:3px;border-radius:2px;background:{ui.UGR_RED}}}
.ft-op input::-moz-range-thumb{{width:9px;height:9px;border-radius:50%;background:{ui.UGR_RED};border:2px solid #fff}}
.ft-op span{{font-size:11px;color:#6B6767;min-width:30px;font-variant-numeric:tabular-nums}}
.ft-mlegend{{position:fixed;left:12px;bottom:40px;z-index:1000;background:rgba(255,255,255,.96);border-radius:12px;
  box-shadow:0 2px 12px rgba(35,31,32,.22);padding:9px 12px 8px;font:12.5px {f['sans']};color:#231F20;max-width:250px;max-height:calc(100% - 120px);overflow:auto}}
.ft-mlegend .t{{font-weight:600;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#6B6767;margin:6px 0 4px}}
.ft-mlegend .t:first-child{{margin-top:0}}
.ft-mlegend .row{{display:flex;flex-direction:column;gap:3px}}
.ft-mlegend .it{{display:flex;align-items:center;gap:6px;white-space:nowrap}}
.ft-mlegend .sw{{width:13px;height:13px;border-radius:3px;flex:none}}
.ft-mlegend .ln{{width:18px;height:0;border-top:2px dashed #231F20;flex:none}}
.ft-mlegend .note{{color:#6B6767;font-size:11.5px;margin-top:6px;line-height:1.35}}
</style>"""


def base(bounds, height_hint: int = 480):
    import folium
    centre = [(bounds[0][0] + bounds[1][0]) / 2, (bounds[0][1] + bounds[1][1]) / 2]
    m = folium.Map(location=centre, zoom_start=12, tiles=None, scrollWheelZoom=False, control_scale=True)
    folium.TileLayer(TILES, name='Satellite imagery', attr='Imagery © Esri', max_zoom=19).add_to(m)
    m.get_root().header.add_child(folium.Element(_css()))
    return m


def overlay(m, name, uri, bounds, opacity=0.85, show=True):
    import folium
    folium.raster_layers.ImageOverlay(uri, bounds, name=name, opacity=opacity, show=show).add_to(m)


def perimeter(m, perimeter_file, colour='#FFFFFF'):
    if not (perimeter_file and Path(perimeter_file).exists()):
        return
    import folium
    import geopandas as gpd
    folium.GeoJson(gpd.read_file(perimeter_file).to_crs(4326), name='Fire perimeter',
                   style_function=lambda _: {'color': colour, 'weight': 2, 'fillOpacity': 0}).add_to(m)


def swatch(colour: str, label: str, shape: str = 'square', opacity: float = 1.0) -> str:
    label = html.escape(label)
    if shape == 'triangle':
        mark = f'<span style="color:{colour};opacity:{opacity};font-size:13px;line-height:1">▲</span>'
    elif shape == 'circle':
        mark = (f'<span class="sw" style="background:{colour};opacity:{opacity};border-radius:50%;'
                'border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.25)"></span>')
    elif shape in ('line', 'solid'):              # dashed (pair) or solid (perimeter) line
        style = 'solid' if shape == 'solid' else 'dashed'
        mark = f'<span class="ln" style="border-top:2.5px {style} {colour}"></span>'
    else:
        mark = f'<span class="sw" style="background:{colour};opacity:{opacity}"></span>'
    return f'<span class="it">{mark}{label}</span>'


def legend(m, sections, note: str = ''):
    """sections: [(title, [swatch(...), ...]), ...]."""
    import folium
    body = ''.join(f'<div class="t">{html.escape(t)}</div><div class="row">{"".join(items)}</div>'
                   for t, items in sections)
    if note:
        body += f'<div class="note">{html.escape(note)}</div>'
    m.get_root().html.add_child(folium.Element(f'<div class="ft-mlegend">{body}</div>'))


# Opacity slider under each layer of the layer box (shown while the layer is on). Images take the
# value as their opacity; lines, points and polygons take it as a factor of their own opacity.
_OPACITY_JS = """
{% macro script(this, kwargs) %}
(function () {
  var lc = {{ this.control.get_name() }};
  function setOp(layer, v) {
    if (layer.eachLayer && !layer.setOpacity) { layer.eachLayer(function (l) { setOp(l, v); }); return; }
    if (layer.setOpacity) { layer.setOpacity(v); return; }          // images and markers
    if (layer.setStyle && layer.options) {                           // lines, points, polygons
      if (layer.ftBase === undefined) layer.ftBase = [layer.options.opacity, layer.options.fillOpacity];
      layer.setStyle({opacity: layer.ftBase[0] * v, fillOpacity: layer.ftBase[1] * v});
    }
  }
  function start(layer) {
    if (layer.ftOp !== undefined) return layer.ftOp;
    if (!layer.eachLayer && layer.setOpacity && layer.options && layer.options.opacity !== undefined) return layer.options.opacity;
    return 1;
  }
  function paint(range, out) {
    range.style.setProperty('--v', range.value + '%');
    out.textContent = range.value + '%';
  }
  var addItem = lc._addItem;
  lc._addItem = function (obj) {
    var label = addItem.call(this, obj);
    if (!obj.overlay || !label || !label.parentNode) return label;
    var layer = obj.layer, box = L.DomUtil.create('div', 'ft-op');
    var range = L.DomUtil.create('input', '', box), out = L.DomUtil.create('span', '', box);
    range.type = 'range'; range.min = 0; range.max = 100; range.step = 5;
    range.value = Math.round(start(layer) * 100);
    range.title = 'Opacity';
    range.setAttribute('aria-label', 'Opacity of ' + label.textContent.trim());
    paint(range, out);
    range.addEventListener('input', function () {
      layer.ftOp = range.value / 100;
      setOp(layer, layer.ftOp);
      paint(range, out);
    });
    L.DomEvent.disableClickPropagation(box);
    L.DomEvent.disableScrollPropagation(box);
    label.parentNode.insertBefore(box, label.nextSibling);
    var check = label.querySelector('input');
    function shown() { box.style.display = check.checked ? '' : 'none'; }
    check.addEventListener('change', shown);
    shown();
    return label;
  };
  lc._update();
})();
{% endmacro %}
"""


def _opacity_sliders(m, control):
    from branca.element import MacroElement
    from jinja2 import Template

    class OpacitySliders(MacroElement):
        _template = Template(_OPACITY_JS)

        def __init__(self, control):
            super().__init__()
            self._name = 'OpacitySliders'
            self.control = control

    OpacitySliders(control).add_to(m)         # after the layer box, so its variable already exists


def show(m, bounds, height=480):
    import folium
    from streamlit_folium import st_folium
    control = folium.LayerControl(collapsed=False, position='topright').add_to(m)
    _opacity_sliders(m, control)
    m.fit_bounds(bounds)
    st_folium(m, height=height, width='stretch', returned_objects=[])


def rgba(c) -> str:
    """(r, g, b, a 0-255) -> css rgba()."""
    return f'rgba({c[0]},{c[1]},{c[2]},{c[3] / 255:.2f})'
