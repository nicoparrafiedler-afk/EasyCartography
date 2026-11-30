# -*- coding: utf-8 -*-
"""Funciones puras (sin QGIS): tamaños de hoja, escalas e intervalos."""
import math

# (ancho, alto) en milímetros, en orientación vertical vertical (portrait)
PAGE_SIZES_MM = {
    "A0": (841.0, 1189.0),
    "A1": (594.0, 841.0),
    "A2": (420.0, 594.0),
    "A3": (297.0, 420.0),
    "A4": (210.0, 297.0),
    "A5": (148.0, 210.0),
    "Carta": (215.9, 279.4),
    "Oficio": (215.9, 330.2),
    "Legal": (215.9, 355.6),
    "Tabloide": (279.4, 431.8),
}

ORIENT_AUTO = "auto"
ORIENT_LANDSCAPE = "landscape"
ORIENT_PORTRAIT = "portrait"


def page_dimensions(size_name, orientation=ORIENT_AUTO, extent_aspect=None):
    """Devuelve (ancho, alto) en mm. ``extent_aspect`` = ancho/alto del área elegida."""
    short, long_ = sorted(PAGE_SIZES_MM[size_name])
    if orientation == ORIENT_AUTO:
        orientation = ORIENT_LANDSCAPE if (extent_aspect is None or extent_aspect >= 1.0) else ORIENT_PORTRAIT
    if orientation == ORIENT_LANDSCAPE:
        return long_, short
    return short, long_


def scale_factor(width, height):
    """Factor de tamaño relativo a una hoja A4 (para escalar fuentes y símbolos)."""
    return max(1.0, min(4.0, min(width, height) / 210.0))


def nice_interval(span, divisions=4):
    """Intervalo 'redondo' (1, 2, 5 x 10^n) para dividir ``span`` en ~``divisions`` partes."""
    if span <= 0 or divisions <= 0:
        return 1.0
    raw = span / divisions
    exp = math.floor(math.log10(raw))
    base = raw / (10 ** exp)
    for step in (1, 2, 5, 10):
        if base <= step:
            return step * (10 ** exp)
    return 10 ** (exp + 1)


def annotation_precision(interval):
    """Decimales necesarios para mostrar un intervalo 1-2-5 x 10^n (grados o metros)."""
    if interval <= 0:
        return 0
    return max(0, -int(math.floor(math.log10(interval))))


_SCALE_STEPS = (1, 2, 2.5, 5)


def round_scale(scale):
    """Menor escala 'redonda' (1:1000, 1:2500, 1:5000...) mayor o igual a ``scale``."""
    if scale <= 0:
        return scale
    for exp in range(0, 10):
        for step in _SCALE_STEPS:
            candidate = step * (10 ** exp)
            if candidate >= scale * (1 - 1e-6):
                return float(candidate)
    return float(scale)
