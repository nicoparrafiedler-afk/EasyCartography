# -*- coding: utf-8 -*-
"""Orquestación: construye la composición de impresión (QGIS 4.0+)."""
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFillSymbol,
    QgsLayoutItemLegend,
    QgsLayoutItemScaleBar,
    QgsLayoutSize,
    QgsPrintLayout,
    QgsProject,
    QgsRectangle,
)

from . import elements as el
from .compat import MM
from .geometry import page_dimensions, scale_factor
from .options import LayoutOptions  # noqa: F401  (reexportado para comodidad)
from .styles import DEFAULT_STYLE, STYLES
from .templates import apply_overrides, build_spec, inset_overlays, orientation_key


def _unique_name(project, base):
    manager = project.layoutManager()
    name, n = base, 2
    while manager.layoutByName(name) is not None:
        name = "%s (%d)" % (base, n)
        n += 1
    return name


def _resolve_crs(project, extent, crs, authid):
    """Reproyecta el área al CRS elegido (si es distinto y válido)."""
    if not authid:
        return extent, crs
    target = QgsCoordinateReferenceSystem(authid)
    if not target.isValid() or target == crs:
        return extent, crs
    try:
        new_extent = QgsCoordinateTransform(crs, target, project).transformBoundingBox(extent)
    except Exception:  # noqa: BLE001
        return extent, crs
    if new_extent.isEmpty() or new_extent.isNull():
        return extent, crs
    return QgsRectangle(new_extent), target


def create_layout(project: QgsProject, extent: QgsRectangle, crs, opts: LayoutOptions,
                  register: bool = True) -> QgsPrintLayout:
    """Crea la composición y la devuelve. Con ``register=True`` (por defecto) la guarda en el
    administrador de composiciones; con False queda temporal (vista previa real)."""
    extent, crs = _resolve_crs(project, QgsRectangle(extent), crs, opts.crs_authid)
    style = STYLES.get(opts.style, STYLES[DEFAULT_STYLE])
    aspect = extent.width() / extent.height() if extent.height() else 1.0
    w, h = page_dimensions(opts.page_size, opts.orientation, aspect)
    f = scale_factor(w, h)
    has_logo = bool(opts.logo_path)
    spec = build_spec(opts.template, w, h, opts.show_overview, has_logo)
    if opts.show_grid and not spec.grid_inside:
        # 7 f = margen que el mapa reserva para marco y anotaciones; + 4 f deja aire respecto al marco
        inset_overlays(spec, 11.0 * f)
    apply_overrides(spec, (opts.custom_layout or {}).get(orientation_key(w, h)))

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    base_name = opts.title.strip() or "Cartografía"
    layout.setName(_unique_name(project, base_name) if register else base_name)
    page = layout.pageCollection().page(0)
    page.setPageSize(QgsLayoutSize(w, h, MM))
    el.safe("fondo de hoja", lambda: page.setPageStyleSymbol(QgsFillSymbol.createSimple({
        "color": style.page_bg, "outline_style": "no"})))

    main_map = el.add_main_map(layout, extent, crs, opts, spec, style, f, project)
    if opts.show_grid:
        el.safe("cuadrícula", lambda: el.add_grid(main_map, extent, crs, style, f, spec.grid_inside))
    if opts.show_overview and "overview" in spec.rects:
        el.safe("mapa de ubicación", lambda: el.add_overview(layout, main_map, extent, style, spec, f))
    el.add_title(layout, opts, spec, style, f)
    if has_logo:
        el.safe("logo", lambda: el.add_logo(layout, opts.logo_path, spec, style))
    if opts.show_legend and "legend" in spec.rects:
        el.safe("leyenda", lambda: el.add_legend(layout, main_map, project, extent, crs, opts, spec, style, f))
    if opts.show_scalebar and "scalebar" in spec.rects:
        el.safe("barra de escala", lambda: el.add_scalebar(layout, main_map, spec, style, f))
    if opts.show_north and "north" in spec.rects:
        el.safe("flecha norte", lambda: el.add_north(layout, main_map, spec, style))
    if opts.show_info and "info" in spec.rects:
        el.safe("cuadro de información", lambda: el.add_info(layout, opts, crs, spec, style, f))

    if opts.auto_adjust:
        margin = max(5.0, 0.02 * min(w, h))
        for item in layout.items():
            if isinstance(item, (QgsLayoutItemLegend, QgsLayoutItemScaleBar)):
                el.safe("ajuste dentro de la hoja", lambda it=item: el.clamp_inside_page(it, w, h, margin))

    if register:
        project.layoutManager().addLayout(layout)
    return layout
