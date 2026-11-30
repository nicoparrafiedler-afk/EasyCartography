# -*- coding: utf-8 -*-
"""Herramienta de mapa: arrastrar un rectángulo para definir el área."""
from qgis.core import QgsPointXY, QgsRectangle
from qgis.gui import QgsMapTool, QgsRubberBand
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QCursor

from .compat import qenum

_POLYGON = qenum("Qgis.GeometryType.Polygon", "QgsWkbTypes.PolygonGeometry")


class AreaSelectTool(QgsMapTool):
    """Dibuja un rectángulo con el ratón y emite ``areaSelected`` al soltar."""

    areaSelected = pyqtSignal(QgsRectangle)
    cancelled = pyqtSignal()

    MIN_PIXELS = 8

    def __init__(self, canvas):
        super().__init__(canvas)
        self._canvas = canvas
        self._start = None
        self._band = QgsRubberBand(canvas, _POLYGON)
        self._band.setColor(QColor(209, 73, 91, 60))
        self._band.setStrokeColor(QColor(209, 73, 91, 230))
        self._band.setWidth(2)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

    # -- ciclo de vida ----------------------------------------------------
    def _reset(self):
        self._start = None
        self._band.reset(_POLYGON)

    def deactivate(self):
        self._reset()
        super().deactivate()

    # -- eventos ----------------------------------------------------------
    def canvasPressEvent(self, event):  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._start = QgsPointXY(event.mapPoint())
        self._band.reset(_POLYGON)

    def canvasMoveEvent(self, event):  # noqa: N802
        if self._start is None:
            return
        self._draw(self._start, QgsPointXY(event.mapPoint()))

    def canvasReleaseEvent(self, event):  # noqa: N802
        if self._start is None or event.button() != Qt.MouseButton.LeftButton:
            return
        end = QgsPointXY(event.mapPoint())
        rect = QgsRectangle(self._start, end)
        mupp = self._canvas.mapUnitsPerPixel()
        too_small = rect.width() < mupp * self.MIN_PIXELS or rect.height() < mupp * self.MIN_PIXELS
        self._reset()
        if not too_small:
            self.areaSelected.emit(rect)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self._reset()
            self.cancelled.emit()
            event.accept()

    # -- ayudas -----------------------------------------------------------
    def _draw(self, p1, p2):
        self._band.reset(_POLYGON)
        for pt in (
            QgsPointXY(p1.x(), p1.y()),
            QgsPointXY(p2.x(), p1.y()),
            QgsPointXY(p2.x(), p2.y()),
            QgsPointXY(p1.x(), p2.y()),
        ):
            self._band.addPoint(pt, False)
        self._band.closePoints()
        self._band.show()
