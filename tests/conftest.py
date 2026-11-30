"""Carga los módulos puros (sin QGIS) como paquete ``ec_pkg`` para poder probarlos con pytest."""
import importlib.util
import os
import sys
import types

ROOT = os.path.join(os.path.dirname(__file__), "..", "easy_cartography")
PURE = ("geometry", "styles", "options", "templates", "layout_edit", "user_config")

pkg = types.ModuleType("ec_pkg")
pkg.__path__ = [ROOT]
sys.modules["ec_pkg"] = pkg
for _name in PURE:
    _spec = importlib.util.spec_from_file_location("ec_pkg." + _name, os.path.join(ROOT, _name + ".py"))
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules["ec_pkg." + _name] = _mod
    setattr(pkg, _name, _mod)
    _spec.loader.exec_module(_mod)
