# -*- coding: utf-8 -*-
"""Plantillas: posiciones (en mm) de cada elemento según tamaño de hoja.

Sin dependencias de QGIS para poder probarlas con pytest.
Cada plantilla devuelve un ``LayoutSpec`` con rectángulos (x, y, ancho, alto).
Las plantillas de usuario (JSON) usan fracciones de la hoja (0-1).
"""
from dataclasses import dataclass, field
from typing import Dict, Set, Tuple

Rect = Tuple[float, float, float, float]

ELEMENT_NAMES = ("title", "map", "legend", "scalebar", "north", "info", "overview", "logo")


@dataclass
class LayoutSpec:
    page_w: float
    page_h: float
    rects: Dict[str, Rect] = field(default_factory=dict)
    overlay: Set[str] = field(default_factory=set)     # elementos sobre el mapa (fondo semitransparente)
    map_frame: bool = True                              # marco alrededor del mapa
    grid_inside: bool = False                           # anotaciones de cuadrícula dentro del mapa
    title_band: bool = True                             # título sobre banda de color


TEMPLATES = {
    "clasica": "Clásica (mapa + panel lateral)",
    "moderna": "Moderna (mapa a sangre)",
    "minimalista": "Minimalista",
}
DEFAULT_TEMPLATE = "clasica"
_BUILTIN_KEYS = frozenset(TEMPLATES)
USER_TEMPLATES = {}


def register_user_templates(items):
    """``items``: dict key -> {"label": str, "data": dict}. Reemplaza las plantillas de usuario."""
    for key in list(USER_TEMPLATES):
        TEMPLATES.pop(key, None)
    USER_TEMPLATES.clear()
    for key, item in items.items():
        if key in _BUILTIN_KEYS:
            continue
        USER_TEMPLATES[key] = item["data"]
        TEMPLATES[key] = item["label"]


def _margin(w, h):
    return max(8.0, 0.03 * min(w, h))


def build_spec(template, w, h, show_overview=True, with_logo=False):
    if template in USER_TEMPLATES:
        spec = _from_user(USER_TEMPLATES[template], w, h)
    else:
        funcs = {"clasica": _classic, "moderna": _modern, "minimalista": _minimal}
        spec = funcs.get(template, _classic)(w, h, show_overview)
    if with_logo and "logo" not in spec.rects:
        _apply_logo(spec)
    return spec


def orientation_key(w, h):
    return "landscape" if w >= h else "portrait"


def apply_overrides(spec, overrides):
    """Reemplaza rectángulos por los del usuario (``overrides``: nombre -> fracciones 0-1)."""
    for name, fr in (overrides or {}).items():
        if name in spec.rects:
            fx, fy, fw, fh = fr
            spec.rects[name] = (fx * spec.page_w, fy * spec.page_h, fw * spec.page_w, fh * spec.page_h)
    return spec


def inset_overlays(spec, pad):
    """Mete los elementos que van sobre el mapa dentro del área libre de marco/anotaciones de la
    cuadrícula (el mapa se reduce ``pad`` mm por lado cuando la cuadrícula va fuera)."""
    mx, my, mw, mh = spec.rects["map"]
    for name in spec.overlay:
        if name in ("map", "title") or name not in spec.rects:
            continue
        x, y, w, h = spec.rects[name]
        inside = x >= mx - 1e-6 and y >= my - 1e-6 and x + w <= mx + mw + 1e-6 and y + h <= my + mh + 1e-6
        if not inside:
            continue
        x = min(max(x, mx + pad), mx + mw - pad - w)
        y = min(max(y, my + pad), my + mh - pad - h)
        spec.rects[name] = (x, y, w, h)
    return spec


def _apply_logo(spec):
    """Reserva el extremo derecho del título para el logo."""
    x, y, w, h = spec.rects["title"]
    lw = min(h * 1.6, 0.25 * w)
    gap = h * 0.08
    spec.rects["title"] = (x, y, w - lw - gap, h)
    spec.rects["logo"] = (x + w - lw, y, lw, h)
    if "title" in spec.overlay:
        spec.overlay.add("logo")


def _from_user(data, w, h):
    key = "landscape" if w >= h else "portrait"
    fractions = data.get(key) or data.get("landscape") or data.get("portrait")
    spec = LayoutSpec(
        w, h,
        overlay=set(data.get("overlay", [])),
        map_frame=bool(data.get("map_frame", True)),
        grid_inside=bool(data.get("grid_inside", False)),
        title_band=bool(data.get("title_band", True)),
    )
    for name, (fx, fy, fw, fh) in fractions.items():
        spec.rects[name] = (fx * w, fy * h, fw * w, fh * h)
    return spec


def validate_user_template(data):
    """Devuelve una lista de problemas (vacía si es válida)."""
    problems = []
    if not isinstance(data, dict) or not data.get("key") or not data.get("label"):
        return ["faltan 'key' o 'label'"]
    blocks = [k for k in ("landscape", "portrait") if k in data]
    if not blocks:
        problems.append("se requiere 'landscape' y/o 'portrait'")
    for block in blocks:
        rects = data[block]
        if not isinstance(rects, dict):
            problems.append("'%s' debe ser un objeto" % block)
            continue
        for needed in ("map", "title"):
            if needed not in rects:
                problems.append("%s: falta '%s'" % (block, needed))
        for name, r in rects.items():
            if name not in ELEMENT_NAMES:
                problems.append("%s: elemento desconocido '%s'" % (block, name))
                continue
            ok = (isinstance(r, (list, tuple)) and len(r) == 4
                  and all(isinstance(v, (int, float)) for v in r))
            if not ok or r[2] <= 0 or r[3] <= 0 or r[0] < 0 or r[1] < 0 \
                    or r[0] + r[2] > 1.0001 or r[1] + r[3] > 1.0001:
                problems.append("%s: '%s' debe ser [x, y, ancho, alto] con valores 0-1 dentro de la hoja"
                                % (block, name))
    return problems


def _classic(w, h, show_overview):
    s = min(w, h)
    m = _margin(w, h)
    g = m / 2.0
    th = 0.10 * s
    spec = LayoutSpec(w, h)
    spec.rects["title"] = (m, m, w - 2 * m, th)
    map_y = m + th + g
    if w >= h:
        sw = 0.22 * w
        map_w = w - 2 * m - sw - g
        map_h = h - map_y - m
        spec.rects["map"] = (m, map_y, map_w, map_h)
        sx = m + map_w + g
        y = map_y
        ns = 0.35 * sw
        if show_overview:
            oh = 0.75 * sw
            spec.rects["overview"] = (sx, y, sw, oh)
            y += oh + g
        spec.rects["north"] = (sx + (sw - ns) / 2.0, y, ns, ns)
        legend_y = y + ns + g
        info_h = 0.55 * sw
        sb_h = 0.22 * sw
        info_y = map_y + map_h - info_h
        sb_y = info_y - g - sb_h
        spec.rects["info"] = (sx, info_y, sw, info_h)
        spec.rects["scalebar"] = (sx, sb_y, sw, sb_h)
        spec.rects["legend"] = (sx, legend_y, sw, max(10.0, sb_y - g - legend_y))
    else:
        ph = 0.20 * h
        map_h = h - map_y - m - g - ph
        map_w = w - 2 * m
        spec.rects["map"] = (m, map_y, map_w, map_h)
        py = map_y + map_h + g
        pw = map_w
        spec.rects["legend"] = (m, py, 0.38 * pw, ph)
        mid_x = m + 0.40 * pw
        mid_w = 0.22 * pw
        ns = min(0.5 * ph, mid_w)
        spec.rects["north"] = (mid_x + (mid_w - ns) / 2.0, py, ns, ns)
        spec.rects["scalebar"] = (mid_x, py + ns + g, mid_w, ph - ns - g)
        spec.rects["info"] = (m + 0.64 * pw, py, 0.36 * pw, ph)
        if show_overview:
            ow = 0.25 * map_w
            spec.rects["overview"] = (m + map_w - ow - 3, map_y + 3, ow, 0.75 * ow)
            spec.overlay.add("overview")
    return spec


def _modern(w, h, show_overview):
    s = min(w, h)
    m = _margin(w, h)
    g = m / 2.0
    th = 0.11 * s
    landscape = w >= h
    spec = LayoutSpec(w, h, map_frame=False, grid_inside=True, title_band=True)
    spec.rects["map"] = (0.0, 0.0, w, h)
    tw = min(0.6 * w, w - 2 * m) if landscape else w - 2 * m
    spec.rects["title"] = (m, m, tw, th)
    lw = 0.22 * w if landscape else 0.42 * w
    spec.rects["legend"] = (m, m + th + g, lw, 0.4 * h)
    ns = 0.09 * s
    spec.rects["north"] = (w - m - ns, m, ns, ns)
    if show_overview:
        ow = 0.2 * w if landscape else 0.32 * w
        spec.rects["overview"] = (w - m - ow, m + ns + g, ow, 0.75 * ow)
    iw = 0.26 * w if landscape else 0.5 * w
    ih = 0.13 * s
    spec.rects["info"] = (w - m - iw, h - m - ih, iw, ih)
    sbw = 0.25 * w if landscape else 0.4 * w
    sbh = 0.08 * s
    spec.rects["scalebar"] = (m, h - m - sbh, sbw, sbh)
    spec.overlay.update({"title", "legend", "north", "overview", "info", "scalebar"})
    return spec


def _minimal(w, h, show_overview):
    s = min(w, h)
    m = 1.5 * _margin(w, h)
    g = m / 3.0
    th = 0.08 * s
    fh = 0.09 * s
    spec = LayoutSpec(w, h, title_band=False)
    spec.rects["title"] = (m, m, w - 2 * m, th)
    map_y = m + th
    map_h = h - map_y - m - fh - g
    map_w = w - 2 * m
    spec.rects["map"] = (m, map_y, map_w, map_h)
    fy = map_y + map_h + g
    spec.rects["scalebar"] = (m, fy, 0.3 * map_w, fh)
    ns = fh
    spec.rects["north"] = (m + 0.35 * map_w, fy, ns, ns)
    spec.rects["info"] = (m + 0.55 * map_w, fy, 0.45 * map_w, fh)
    lw = 0.2 * map_w if w >= h else 0.35 * map_w
    spec.rects["legend"] = (m + 3, map_y + 3, lw, 0.35 * map_h)
    spec.overlay.update({"legend", "overview"})
    if show_overview:
        ow = 0.2 * map_w if w >= h else 0.32 * map_w
        spec.rects["overview"] = (m + map_w - ow - 3, map_y + 3, ow, 0.75 * ow)
    return spec


def shrink(rect: Rect, pad: float) -> Rect:
    x, y, w, h = rect
    return (x + pad, y + pad, max(1.0, w - 2 * pad), max(1.0, h - 2 * pad))
