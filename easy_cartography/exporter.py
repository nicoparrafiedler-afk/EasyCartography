# -*- coding: utf-8 -*-
"""Exportación de la composición a PDF o imagen."""
import os
import re

from qgis.core import QgsLayoutExporter

from .compat import qenum

FORMATS = {"pdf": ".pdf", "png": ".png", "jpg": ".jpg"}


def safe_filename(name):
    return re.sub(r"[^\w\-. ]", "_", name).strip() or "cartografia"


def export_layout(layout, fmt, directory, dpi=300):
    """Exporta ``layout``. Devuelve (ok, ruta_o_mensaje)."""
    if fmt not in FORMATS:
        return False, "Formato no soportado: %s" % fmt
    if not directory or not os.path.isdir(directory):
        return False, "La carpeta de exportación no existe: %s" % directory
    path = os.path.join(directory, safe_filename(layout.name()) + FORMATS[fmt])
    exporter = QgsLayoutExporter(layout)
    if fmt == "pdf":
        settings = QgsLayoutExporter.PdfExportSettings()
        settings.dpi = float(dpi)
        result = exporter.exportToPdf(path, settings)
    else:
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = int(dpi)
        result = exporter.exportToImage(path, settings)
    success = qenum("QgsLayoutExporter.ExportResult.Success", "QgsLayoutExporter.Success")
    if result == success:
        return True, path
    return False, "Falló la exportación (código %s)" % result
