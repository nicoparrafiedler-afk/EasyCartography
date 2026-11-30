# -*- coding: utf-8 -*-
"""Estilos visuales de los elementos de la composición (no de las capas)."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class CartoStyle:
    key: str
    label: str
    font_family: str
    page_bg: str          # fondo de la hoja
    text: str             # texto general
    title_bg: Optional[str]   # banda del título (None = sin banda)
    title_text: str
    panel_fill: str       # fondo de paneles (leyenda, info...)
    panel_alpha: int      # 0-255 (para paneles superpuestos)
    frame: str            # color de marcos
    accent: str           # color de acento (mapa de ubicación)


_BUILTIN = (
    CartoStyle("clasico", "Clásico", "Arial", "#ffffff", "#1c1c1c",
               "#2b4a5e", "#ffffff", "#ffffff", 255, "#2b4a5e", "#d1495b"),
    CartoStyle("oscuro", "Oscuro", "Arial", "#1d232a", "#e8e8e8",
               "#11161b", "#f2f2f2", "#2a323b", 235, "#4a5560", "#f2a541"),
    CartoStyle("suave", "Suave (tonos tierra)", "Georgia", "#f6f1e7", "#3d352b",
               "#8a6f4d", "#fffaf0", "#fbf7ee", 245, "#8a6f4d", "#b5523b"),
    CartoStyle("monocromo", "Monocromo", "Helvetica", "#ffffff", "#000000",
               None, "#000000", "#ffffff", 255, "#000000", "#000000"),
)

STYLES = {s.key: s for s in _BUILTIN}
DEFAULT_STYLE = "clasico"
_user_keys = set()


def register_user_styles(styles):
    """Reemplaza los estilos de usuario registrados por ``styles`` (dict key -> CartoStyle)."""
    for key in _user_keys:
        STYLES.pop(key, None)
    _user_keys.clear()
    for key, style in styles.items():
        STYLES[key] = style
        _user_keys.add(key)
