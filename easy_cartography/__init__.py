# -*- coding: utf-8 -*-
"""Easy Cartography: cartografías automáticas para QGIS 4.0+."""


def classFactory(iface):  # noqa: N802 (nombre exigido por QGIS)
    from .plugin import EasyCartographyPlugin

    return EasyCartographyPlugin(iface)
