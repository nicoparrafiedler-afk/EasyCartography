# -*- coding: utf-8 -*-
"""Creación de cada elemento de la composición (título, mapa, leyenda, etc.)."""
import os

from qgis.core import (
    QgsCoordinateTransform,
    QgsFillSymbol,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemMapGrid,
    QgsLayoutItemMapOverview,
    QgsLayoutItemPicture,
    QgsLayoutItemScaleBar,
    QgsLayoutMeasurement,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsMessageLog,
    QgsRectangle,
    QgsTextFormat,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

from .compat import MM, optional_enum, qenum
from .geometry import annotation_precision, nice_interval, round_scale
from .options import LEGEND_ALL, LEGEND_VISIBLE
from .templates import shrink

MAP_ID = "Mapa principal"
OVERVIEW_ID = "Mapa de ubicación"
LOG_TAG = "Easy Cartography"


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def safe(step, func):
    """Ejecuta un paso opcional: si falla lo registra y sigue (la composición se crea igual)."""
    try:
        return func()
    except Exception as exc:  # noqa: BLE001
        QgsMessageLog.logMessage("%s: %s" % (step, exc), LOG_TAG)
        return None


def color(hex_, alpha=255):
    c = QColor(hex_)
    c.setAlpha(alpha)
    return c


def place(item, rect):
    x, y, w, h = rect
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))


def frame(item, color_hex, width=0.3):
    item.setFrameEnabled(True)
    item.setFrameStrokeColor(color(color_hex))
    item.setFrameStrokeWidth(QgsLayoutMeasurement(width, MM))


def panel(item, style):
    item.setBackgroundEnabled(True)
    item.setBackgroundColor(color(style.panel_fill, style.panel_alpha))
    frame(item, style.frame, 0.25)


def text_format(style, size_pt, color_hex, bold=False):
    font = QFont(style.font_family)
    font.setBold(bold)
    fmt = QgsTextFormat()
    fmt.setFont(font)
    fmt.setSize(size_pt)
    fmt.setColor(color(color_hex))
    return fmt


# ---------------------------------------------------------------------------
# etiquetas, título, logo, info
# ---------------------------------------------------------------------------
def add_label(layout, text, rect, style, size_pt, color_hex, bold=False,
              halign=Qt.AlignmentFlag.AlignLeft, bg=None, frame_color=None, margin=2.0):
    label = QgsLayoutItemLabel(layout)
    label.setText(text)
    safe("texto de etiqueta", lambda: label.setTextFormat(text_format(style, size_pt, color_hex, bold)))
    label.setHAlign(halign)
    label.setVAlign(Qt.AlignmentFlag.AlignVCenter)
    safe("margen de etiqueta", lambda: label.setMargin(margin))
    if bg is not None:
        label.setBackgroundEnabled(True)
        label.setBackgroundColor(bg)
    if frame_color:
        frame(label, frame_color, 0.25)
    layout.addLayoutItem(label)
    place(label, rect)
    return label


def add_title(layout, opts, spec, style, f):
    x, y, w, h = spec.rects["title"]
    band = spec.title_band and style.title_bg is not None
    overlay = "title" in spec.overlay
    bg = None
    text_color = style.title_text if band else style.text
    if band:
        bg = color(style.title_bg, 235 if overlay else 255)
    elif overlay:
        bg = color(style.panel_fill, style.panel_alpha)
    has_sub = bool(opts.subtitle.strip())
    t_h = h * (0.64 if has_sub else 1.0)
    pad = 3.0 * f ** 0.5
    add_label(layout, opts.title, (x, y, w, t_h), style, 18 * f, text_color, True, bg=bg, margin=pad)
    if has_sub:
        add_label(layout, opts.subtitle, (x, y + t_h, w, h - t_h), style, 10 * f, text_color, False,
                  bg=bg, margin=pad)


def add_logo(layout, path, spec, style):
    if not path or not os.path.isfile(path) or "logo" not in spec.rects:
        return None
    pic = QgsLayoutItemPicture(layout)
    pic.setPicturePath(path)
    mode = optional_enum("QgsLayoutItemPicture.ResizeMode.Zoom", "QgsLayoutItemPicture.Zoom")
    if mode is not None:
        pic.setResizeMode(mode)
    layout.addLayoutItem(pic)
    place(pic, spec.rects["logo"])
    pic.setBackgroundEnabled(True)
    pic.setBackgroundColor(color(style.panel_fill, 255))
    return pic


def add_info(layout, opts, crs, spec, style, f):
    crs_text = crs.authid()
    desc = crs.description()
    if desc:
        crs_text = "%s – %s" % (crs_text, desc)
    lines = [
        "Sistema de referencia: %s" % crs_text,
        "Escala 1:[%% format_number(map_get(item_variables('%s'), 'map_scale'), 0) %%]" % MAP_ID,
        "Fecha: [% format_date(now(), 'dd-MM-yyyy') %]",
    ]
    if opts.author.strip():
        lines.append("Elaboración: %s" % opts.author.strip())
    if opts.source.strip():
        lines.append("Fuente: %s" % opts.source.strip())
    bg = color(style.panel_fill, style.panel_alpha)
    return add_label(layout, "\n".join(lines), spec.rects["info"], style, 7.5 * f, style.text,
                     False, bg=bg, frame_color=style.frame, margin=2.5)


# ---------------------------------------------------------------------------
# mapas
# ---------------------------------------------------------------------------
def add_main_map(layout, extent, crs, opts, spec, style, f, project=None):
    rect = spec.rects["map"]
    if opts.show_grid and not spec.grid_inside:
        rect = shrink(rect, 7.0 * f)   # espacio para marco y anotaciones de la cuadrícula
    item = QgsLayoutItemMap(layout)
    item.setId(MAP_ID)
    layout.addLayoutItem(item)
    place(item, rect)
    item.setCrs(crs)
    if opts.map_layer_ids is not None and project is not None:
        wanted = set(opts.map_layer_ids)
        ordered = [l for l in project.layerTreeRoot().layerOrder() if l.id() in wanted]
        item.setLayers(ordered)
        item.setKeepLayerSet(True)
    item.zoomToExtent(extent)
    if opts.fixed_scale:
        item.setScale(float(opts.fixed_scale))
    elif opts.round_scale:
        item.setScale(round_scale(item.scale()))
    if spec.map_frame:
        frame(item, style.frame, 0.4)
    return item


def add_grid(item, extent, crs, style, f, inside):
    grid = QgsLayoutItemMapGrid("Cuadrícula", item)
    grid.setCrs(crs)
    interval_x = nice_interval(extent.width(), 4)
    interval_y = nice_interval(extent.height(), 4)
    grid.setIntervalX(interval_x)
    grid.setIntervalY(interval_y)
    grid_style = optional_enum("Qgis.MapGridStyle.FrameAnnotationsOnly",
                               "QgsLayoutItemMapGrid.FrameAnnotationsOnly")
    if grid_style is not None:
        grid.setStyle(grid_style)
    zebra = optional_enum("Qgis.MapGridFrameStyle.Zebra", "QgsLayoutItemMapGrid.Zebra")
    if zebra is not None:
        grid.setFrameStyle(zebra)
    grid.setFrameWidth(1.8 * f)
    grid.setFramePenSize(0.25)
    grid.setFrameFillColor1(color(style.frame))
    grid.setFrameFillColor2(color("#ffffff"))
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(annotation_precision(min(interval_x, interval_y)))
    grid.setAnnotationFontColor(color(style.text if not inside else style.frame))
    safe("fuente de cuadrícula", lambda: grid.setAnnotationTextFormat(text_format(style, 7 * f, style.text)))
    outside = optional_enum("Qgis.MapGridAnnotationPosition.OutsideMapFrame",
                            "QgsLayoutItemMapGrid.OutsideMapFrame")
    inside_pos = optional_enum("Qgis.MapGridAnnotationPosition.InsideMapFrame",
                               "QgsLayoutItemMapGrid.InsideMapFrame")
    vertical = optional_enum("Qgis.MapGridAnnotationDirection.VerticalDescending",
                             "QgsLayoutItemMapGrid.VerticalDescending")
    for idx, name in enumerate(("Left", "Right", "Top", "Bottom")):
        side = optional_enum("Qgis.MapGridBorderSide.%s" % name, "QgsLayoutItemMapGrid.%s" % name)
        if side is None:
            continue
        grid.setAnnotationPosition(inside_pos if inside else outside, side)
        if vertical is not None and idx < 2:
            grid.setAnnotationDirection(vertical, side)
    item.grids().addGrid(grid)


def add_overview_grid(inset, extent, style, f):
    """Cuadrícula tenue con coordenadas dentro del marco de la miniatura."""
    crs = inset.crs()
    interval = nice_interval(extent.width(), 5)
    grid = QgsLayoutItemMapGrid("Coordenadas miniatura", inset)
    grid.setCrs(crs)
    grid.setIntervalX(interval)
    grid.setIntervalY(interval)
    lines = optional_enum("Qgis.MapGridStyle.Lines", "QgsLayoutItemMapGrid.Solid")
    if lines is not None:
        grid.setStyle(lines)
    safe("líneas de cuadrícula miniatura", lambda: grid.setGridLineColor(color("#b0b0b0")))
    safe("ancho de línea miniatura", lambda: grid.setGridLineWidth(0.1))
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(annotation_precision(interval))
    grid.setAnnotationFontColor(color(style.text))
    safe("fuente miniatura", lambda: grid.setAnnotationTextFormat(text_format(style, 5.5 * f, style.text)))
    inside_pos = optional_enum("Qgis.MapGridAnnotationPosition.InsideMapFrame",
                               "QgsLayoutItemMapGrid.InsideMapFrame")
    vertical = optional_enum("Qgis.MapGridAnnotationDirection.VerticalDescending",
                             "QgsLayoutItemMapGrid.VerticalDescending")
    for idx, name in enumerate(("Left", "Right", "Top", "Bottom")):
        side = optional_enum("Qgis.MapGridBorderSide.%s" % name, "QgsLayoutItemMapGrid.%s" % name)
        if side is None:
            continue
        if inside_pos is not None:
            grid.setAnnotationPosition(inside_pos, side)
        if vertical is not None and idx < 2:
            grid.setAnnotationDirection(vertical, side)
    inset.grids().addGrid(grid)


def add_overview(layout, main_map, extent, style, spec, f=1.0):
    inset = QgsLayoutItemMap(layout)
    inset.setId(OVERVIEW_ID)
    layout.addLayoutItem(inset)
    place(inset, spec.rects["overview"])
    inset.setCrs(main_map.crs())
    wide = QgsRectangle(extent)
    wide.scale(8.0)
    inset.zoomToExtent(wide)
    safe("coordenadas de la miniatura", lambda: add_overview_grid(inset, wide, style, f))
    overview = QgsLayoutItemMapOverview("Área del mapa", inset)
    overview.setLinkedMap(main_map)
    fill = QColor(style.accent)
    fill.setAlpha(80)
    overview.setFrameSymbol(QgsFillSymbol.createSimple({
        "color": "%d,%d,%d,%d" % (fill.red(), fill.green(), fill.blue(), fill.alpha()),
        "outline_color": style.accent, "outline_width": "0.5",
    }))
    inset.overviews().addOverview(overview)
    inset.setBackgroundEnabled(True)
    inset.setBackgroundColor(color("#ffffff"))
    frame(inset, style.frame, 0.4)
    return inset


# ---------------------------------------------------------------------------
# leyenda
# ---------------------------------------------------------------------------
def _legend_sync(legend, manual):
    """QGIS 4 usa setSyncMode(); setAutoUpdateModel() está obsoleto desde 4.0."""
    mode = optional_enum("Qgis.LegendSyncMode.Manual" if manual else "Qgis.LegendSyncMode.AllProject")
    if mode is not None and hasattr(legend, "setSyncMode"):
        legend.setSyncMode(mode)
    else:
        legend.setAutoUpdateModel(not manual)


def _filter_legend(legend, project, extent, extent_crs, mode):
    """Quita de la leyenda las capas ocultas y (según el modo) las que no tocan el área."""
    _legend_sync(legend, manual=True)
    root = legend.model().rootGroup()
    tree = project.layerTreeRoot()
    for node in list(root.findLayers()):
        layer = node.layer()
        if layer is None:
            continue
        tree_node = tree.findLayer(layer.id())
        keep = tree_node.isVisible() if tree_node is not None else True
        if keep and mode != LEGEND_VISIBLE:
            try:
                box = QgsCoordinateTransform(extent_crs, layer.crs(), project).transformBoundingBox(extent)
                keep = layer.extent().intersects(box)
            except Exception:  # noqa: BLE001
                keep = True
        if not keep and node.parent() is not None:
            node.parent().removeChildNode(node)
    for group in reversed(list(root.findGroups(True))):
        if not group.children() and group.parent() is not None:
            group.parent().removeChildNode(group)


def _filter_legend_ids(legend, ids):
    """Deja en la leyenda solo las capas elegidas por el usuario."""
    _legend_sync(legend, manual=True)
    root = legend.model().rootGroup()
    wanted = set(ids)
    for node in list(root.findLayers()):
        layer = node.layer()
        if (layer is None or layer.id() not in wanted) and node.parent() is not None:
            node.parent().removeChildNode(node)
    for group in reversed(list(root.findGroups(True))):
        if not group.children() and group.parent() is not None:
            group.parent().removeChildNode(group)


def _legend_fonts(legend, style, f):
    kinds = {"Title": (12 * f, True), "Group": (10 * f, True),
             "Subgroup": (9 * f, True), "SymbolLabel": (8 * f, False)}
    for name, (size, bold) in kinds.items():
        kind = optional_enum("QgsLegendStyle.Style.%s" % name, "QgsLegendStyle.%s" % name)
        if kind is not None:
            legend.rstyle(kind).setTextFormat(text_format(style, size, style.text, bold))


def _item_size_pos(item):
    size = item.sizeWithUnits()
    pos = item.positionWithUnits()
    return pos.x(), pos.y(), size.width(), size.height()


def autofit_legend(legend, rect):
    """Ajusta la leyenda a su contenido; si es más alta que su espacio, la reparte en columnas
    mientras quepan a lo ancho."""
    _x, _y, rect_w, rect_h = rect
    legend.adjustBoxSize()
    n = 1
    while n < 4:
        _lx, _ly, lw, lh = _item_size_pos(legend)
        if lh <= rect_h:
            break
        legend.setColumnCount(n + 1)
        legend.adjustBoxSize()
        _lx, _ly, lw2, lh2 = _item_size_pos(legend)
        if lw2 > rect_w or lh2 >= lh:
            legend.setColumnCount(n)
            legend.adjustBoxSize()
            break
        n += 1


def clamp_inside_page(item, page_w, page_h, margin):
    """Mueve un elemento que se autodimensiona para que no salga de la hoja."""
    x, y, w, h = _item_size_pos(item)
    nx = min(max(x, margin), max(margin, page_w - margin - w))
    ny = min(max(y, margin), max(margin, page_h - margin - h))
    if abs(nx - x) > 1e-6 or abs(ny - y) > 1e-6:
        item.attemptMove(QgsLayoutPoint(nx, ny, MM))


def add_legend(layout, main_map, project, extent, crs, opts, spec, style, f):
    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("Leyenda")
    legend.setLinkedMap(main_map)
    _legend_sync(legend, manual=False)
    layout.addLayoutItem(legend)
    if opts.legend_layer_ids is not None:
        safe("capas de leyenda", lambda: _filter_legend_ids(legend, opts.legend_layer_ids))
    elif opts.legend_mode != LEGEND_ALL:
        safe("filtro de leyenda", lambda: _filter_legend(legend, project, extent, crs, opts.legend_mode))
    x, y, _w, _h = spec.rects["legend"]
    legend.attemptMove(QgsLayoutPoint(x, y, MM))
    panel(legend, style)
    safe("símbolos de leyenda", lambda: (legend.setSymbolWidth(7 * f), legend.setSymbolHeight(4 * f),
                                         legend.setBoxSpace(2 * f)))
    safe("fuentes de leyenda", lambda: _legend_fonts(legend, style, f))
    if opts.auto_adjust:
        safe("autoajuste de leyenda", lambda: autofit_legend(legend, spec.rects["legend"]))
    return legend


# ---------------------------------------------------------------------------
# escala y norte
# ---------------------------------------------------------------------------
def add_scalebar(layout, main_map, spec, style, f):
    bar = QgsLayoutItemScaleBar(layout)
    bar.setLinkedMap(main_map)
    bar.setStyle("Single Box")
    layout.addLayoutItem(bar)
    units = qenum("Qgis.DistanceUnit.Kilometers" if main_map.scale() >= 15000 else "Qgis.DistanceUnit.Meters")
    bar.applyDefaultSize(units)
    safe("fuente de escala", lambda: bar.setTextFormat(text_format(style, 8 * f, style.text)))
    overlay = "scalebar" in spec.overlay
    bar.setBackgroundEnabled(overlay)
    if overlay:
        bar.setBackgroundColor(color(style.panel_fill, style.panel_alpha))
    x, y, _w, _h = spec.rects["scalebar"]
    bar.attemptMove(QgsLayoutPoint(x, y, MM))
    return bar


def add_north(layout, main_map, spec, style):
    pic = QgsLayoutItemPicture(layout)
    pic.setPicturePath(":/images/north_arrows/layout_default_north_arrow.svg")
    pic.setLinkedMap(main_map)
    layout.addLayoutItem(pic)
    place(pic, spec.rects["north"])
    if "north" in spec.overlay:
        pic.setBackgroundEnabled(True)
        pic.setBackgroundColor(color(style.panel_fill, style.panel_alpha))
    return pic
