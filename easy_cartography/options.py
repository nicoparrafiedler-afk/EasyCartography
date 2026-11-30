# -*- coding: utf-8 -*-
"""Opciones de la cartografía (sin dependencias de QGIS)."""
from dataclasses import dataclass
from typing import Optional

LEGEND_VISIBLE_IN_AREA = "area"   # solo capas visibles que intersectan el área
LEGEND_VISIBLE = "visible"        # todas las capas visibles
LEGEND_ALL = "all"                # todas las capas del proyecto

EXPORT_NONE = "none"

# (etiqueta, authid). authid vacío = mismo CRS que el proyecto.
CRS_PRESETS = [
    ("Igual que el proyecto", ""),
    ("WGS 84 / UTM 18S (EPSG:32718)", "EPSG:32718"),
    ("WGS 84 / UTM 19S (EPSG:32719)", "EPSG:32719"),
    ("SIRGAS 2000 / UTM 18S (EPSG:31978)", "EPSG:31978"),
    ("SIRGAS 2000 / UTM 19S (EPSG:31979)", "EPSG:31979"),
    ("SIRGAS 2000 geográficas (EPSG:4674)", "EPSG:4674"),
    ("WGS 84 geográficas (EPSG:4326)", "EPSG:4326"),
    ("WGS 84 / Pseudo-Mercator (EPSG:3857)", "EPSG:3857"),
]


@dataclass
class LayoutOptions:
    title: str = "Cartografía"
    subtitle: str = ""
    author: str = ""
    source: str = ""
    logo_path: str = ""
    page_size: str = "A3"
    orientation: str = "auto"
    template: str = "clasica"
    style: str = "clasico"
    crs_authid: str = ""
    fixed_scale: Optional[float] = None   # None = ajustar al área
    round_scale: bool = True
    show_grid: bool = True
    show_overview: bool = True
    show_legend: bool = True
    show_scalebar: bool = True
    show_north: bool = True
    show_info: bool = True
    legend_mode: str = LEGEND_VISIBLE_IN_AREA
    # Capas elegidas por el usuario (ids). None = comportamiento automático (capas visibles).
    map_layer_ids: Optional[list] = None
    legend_layer_ids: Optional[list] = None
    export_format: str = EXPORT_NONE      # none | pdf | png | jpg
    export_dpi: int = 300
    export_dir: str = ""
    # Posiciones editadas a mano: {"landscape": {nombre: (fx, fy, fw, fh)}, "portrait": {...}} (fracciones 0-1)
    custom_layout: Optional[dict] = None
    auto_adjust: bool = True   # leyenda y escala se ajustan al contenido y quedan dentro de la hoja
