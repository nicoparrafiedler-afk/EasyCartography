# -*- coding: utf-8 -*-
"""Resolución tolerante de enumeraciones de la API de QGIS.

El plugin apunta a QGIS 4.0+ (Qt6), pero algunas enumeraciones han cambiado de
ubicación entre versiones. ``qenum`` prueba varias rutas y devuelve la primera
que exista.
"""
import qgis.core as _qc


def qenum(*paths):
    """Devuelve el primer atributo resoluble de ``paths`` (p. ej. 'Qgis.LayoutUnit.Millimeters')."""
    for path in paths:
        parts = path.split(".")
        try:
            obj = getattr(_qc, parts[0])
            for part in parts[1:]:
                obj = getattr(obj, part)
            return obj
        except AttributeError:
            continue
    raise LookupError("Enumeración no encontrada: %s" % ", ".join(paths))


def optional_enum(*paths):
    """Como ``qenum`` pero devuelve None si no existe."""
    try:
        return qenum(*paths)
    except LookupError:
        return None


MM = qenum("Qgis.LayoutUnit.Millimeters", "QgsUnitTypes.LayoutMillimeters")
