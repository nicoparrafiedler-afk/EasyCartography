# -*- coding: utf-8 -*-
"""Vista previa interactiva de la hoja: arrastrar para mover, esquinas para redimensionar."""
from qgis.PyQt.QtCore import QPointF, QRectF, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QCursor, QFont, QPainter, QPen
from qgis.PyQt.QtWidgets import QWidget

from . import layout_edit as ed
from .geometry import page_dimensions
from .styles import DEFAULT_STYLE, STYLES
from .templates import apply_overrides, build_spec, orientation_key

_LABELS = {"map": "Mapa", "title": "Título", "legend": "Leyenda", "scalebar": "Escala",
           "north": "N", "info": "Info", "overview": "Ubicación", "logo": "Logo"}
_ORDER = ("map", "overview", "title", "logo", "legend", "scalebar", "north", "info")
_HANDLE_PX = 9
_SNAP_PX = 7


class LayoutPreview(QWidget):
    changed = pyqtSignal()   # el usuario movió o redimensionó un elemento

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 250)
        self.setMouseTracking(True)
        self.auto_adjust = True
        self._spec = None
        self._style = STYLES[DEFAULT_STYLE]
        self._enabled = {}
        self._params = None
        self._overrides = {"landscape": {}, "portrait": {}}   # fracciones por orientación
        self._rects = {}
        self._selected = None
        self._drag = None          # (modo, nombre, handle, punto_inicio_mm, rect_inicio)
        self._guides = ([], [])

    # -- estado ---------------------------------------------------------------
    @property
    def overrides(self):
        return {k: dict(v) for k, v in self._overrides.items() if v}

    def has_overrides(self):
        return any(self._overrides.values())

    def reset_overrides(self):
        self._overrides = {"landscape": {}, "portrait": {}}
        self._selected = None
        self._rebuild()
        self.changed.emit()

    def clear_for_template_change(self):
        self._overrides = {"landscape": {}, "portrait": {}}

    def set_state(self, page_size, orientation, template, style_key, extent_aspect, enabled, has_logo):
        self._params = (page_size, orientation, template, extent_aspect, has_logo)
        self._style = STYLES.get(style_key, STYLES[DEFAULT_STYLE])
        self._enabled = enabled
        self._rebuild()

    def _spec_for(self, w, h, with_overrides=True):
        _size, _orient, template, _aspect, has_logo = self._params
        spec = build_spec(template, w, h, self._enabled.get("overview", True), has_logo)
        if with_overrides:
            apply_overrides(spec, self._overrides[orientation_key(w, h)])
        return spec

    def _rebuild(self):
        if self._params is None:
            return
        size, orientation, _template, aspect, _logo = self._params
        w, h = page_dimensions(size, orientation, aspect)
        self._spec = self._spec_for(w, h)
        self._rects = dict(self._spec.rects)
        self.update()

    def template_dict_fractions(self):
        """Posiciones actuales (con ediciones) para ambas orientaciones, en fracciones."""
        size = self._params[0]
        out = {}
        for orient in ("landscape", "portrait"):
            w, h = page_dimensions(size, orient)
            spec = self._spec_for(w, h)
            out[orient] = {n: ed.to_fractions(r, w, h) for n, r in spec.rects.items()}
        return out, self._spec

    # -- geometría de pantalla ----------------------------------------------------
    def _frame(self):
        area = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        k = min(area.width() / self._spec.page_w, area.height() / self._spec.page_h)
        ox = area.x() + (area.width() - self._spec.page_w * k) / 2.0
        oy = area.y() + (area.height() - self._spec.page_h * k) / 2.0
        return k, ox, oy

    def _to_mm(self, pos):
        k, ox, oy = self._frame()
        return ((pos.x() - ox) / k, (pos.y() - oy) / k)

    def _screen_rect(self, rect):
        k, ox, oy = self._frame()
        x, y, w, h = rect
        return QRectF(ox + x * k, oy + y * k, w * k, h * k)

    def _visible_names(self):
        return [n for n in _ORDER if n in self._rects and self._enabled.get(n, True)]

    def _handle_at(self, pos):
        if self._selected is None or self._selected not in self._rects:
            return None
        r = self._screen_rect(self._rects[self._selected])
        for name, pt in (("tl", r.topLeft()), ("tr", r.topRight()), ("bl", r.bottomLeft()), ("br", r.bottomRight())):
            if abs(pos.x() - pt.x()) <= _HANDLE_PX and abs(pos.y() - pt.y()) <= _HANDLE_PX:
                return name
        return None

    def _element_at(self, pos):
        for name in reversed(self._visible_names()):
            if self._screen_rect(self._rects[name]).contains(QPointF(pos)):
                return name
        return None

    # -- ratón ----------------------------------------------------------------
    def mousePressEvent(self, event):  # noqa: N802
        if self._spec is None or event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position() if hasattr(event, "position") else QPointF(event.pos())
        handle = self._handle_at(pos)
        if handle:
            name = self._selected
            mode = "resize"
        else:
            name = self._element_at(pos)
            mode = "move"
            self._selected = name
        if name is None:
            self.update()
            return
        self._drag = (mode, name, handle, self._to_mm(pos), self._rects[name])
        self.update()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._spec is None:
            return
        pos = event.position() if hasattr(event, "position") else QPointF(event.pos())
        if self._drag is None:
            self._update_cursor(pos)
            return
        mode, name, handle, start, rect0 = self._drag
        mx, my = self._to_mm(pos)
        dx, dy = mx - start[0], my - start[1]
        page_w, page_h = self._spec.page_w, self._spec.page_h
        k, _ox, _oy = self._frame()
        threshold = _SNAP_PX / k
        margin = max(8.0, 0.03 * min(page_w, page_h))
        others = [r for n, r in self._rects.items() if n != name and n in self._visible_names()]
        self._guides = ([], [])
        if mode == "move":
            x, y, w, h = rect0
            rect = (x + dx, y + dy, w, h)
            rect = ed.clamp_rect(rect, page_w, page_h)
            if self.auto_adjust:
                rect, gx, gy = ed.snap_move(rect, others, page_w, page_h, threshold, margin)
                rect = ed.clamp_rect(rect, page_w, page_h)
                self._guides = (gx, gy)
        else:
            rect = ed.resize_rect(rect0, handle, dx, dy)
            if self.auto_adjust:
                rect, gx, gy = ed.snap_resize(rect, handle, others, page_w, page_h, threshold, margin)
                self._guides = (gx, gy)
            rect = ed.clamp_rect(rect, page_w, page_h)
        self._rects[name] = rect
        self.update()

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._drag is None:
            return
        _mode, name, _handle, _start, rect0 = self._drag
        self._drag = None
        self._guides = ([], [])
        if self.auto_adjust:
            visible = {n: r for n, r in self._rects.items() if n in self._visible_names()}
            self._rects[name] = ed.separate(name, visible, self._spec.page_w, self._spec.page_h)
            blockers = [r for n, r in visible.items() if n != name and n not in ed.NO_OVERLAP_IGNORE]
            if name not in ed.NO_OVERLAP_IGNORE and any(ed.overlaps(self._rects[name], r) for r in blockers):
                self._rects[name] = rect0   # no hay hueco libre: vuelve a donde estaba
        if self._rects[name] != rect0:
            orient = orientation_key(self._spec.page_w, self._spec.page_h)
            self._overrides[orient][name] = ed.to_fractions(self._rects[name], self._spec.page_w,
                                                            self._spec.page_h)
            self.changed.emit()
        self.update()

    def _update_cursor(self, pos):
        handle = self._handle_at(pos)
        if handle in ("tl", "br"):
            self.setCursor(QCursor(Qt.CursorShape.SizeFDiagCursor))
        elif handle in ("tr", "bl"):
            self.setCursor(QCursor(Qt.CursorShape.SizeBDiagCursor))
        elif self._element_at(pos):
            self.setCursor(QCursor(Qt.CursorShape.OpenHandCursor))
        else:
            self.unsetCursor()

    # -- dibujo ---------------------------------------------------------------
    def paintEvent(self, _event):  # noqa: N802
        if self._spec is None:
            return
        spec, style = self._spec, self._style
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k, ox, oy = self._frame()
        p.setPen(QPen(QColor("#888888"), 1))
        p.setBrush(QColor(style.page_bg))
        p.drawRect(QRectF(ox, oy, spec.page_w * k, spec.page_h * k))
        font = QFont(self.font())
        font.setPixelSize(max(8, int(spec.page_h * k * 0.035)))
        p.setFont(font)
        for name in self._visible_names():
            r = self._screen_rect(self._rects[name])
            if name == "map":
                fill, text = QColor("#cfe3ea"), QColor("#2b4a5e")
            elif name == "title" and spec.title_band and style.title_bg:
                fill, text = QColor(style.title_bg), QColor(style.title_text)
            else:
                fill, text = QColor(style.panel_fill), QColor(style.text)
                if name in spec.overlay:
                    fill.setAlpha(style.panel_alpha)
            p.setPen(QPen(QColor(style.frame), 1))
            p.setBrush(fill)
            p.drawRect(r)
            p.setPen(text)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, _LABELS[name])
        # guías de imán
        gx, gy = self._guides
        p.setPen(QPen(QColor("#d1495b"), 1, Qt.PenStyle.DashLine))
        for x in gx:
            p.drawLine(QPointF(ox + x * k, oy), QPointF(ox + x * k, oy + spec.page_h * k))
        for y in gy:
            p.drawLine(QPointF(ox, oy + y * k), QPointF(ox + spec.page_w * k, oy + y * k))
        # selección y tiradores
        if self._selected in self._rects and self._enabled.get(self._selected, True):
            r = self._screen_rect(self._rects[self._selected])
            p.setPen(QPen(QColor("#d1495b"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r)
            p.setBrush(QColor("#ffffff"))
            for pt in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
                p.drawRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8))
        p.end()
