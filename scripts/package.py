"""Genera dist/easy_cartography-<version>.zip listo para 'Instalar a partir de ZIP'."""
import configparser
import os
import zipfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
PLUGIN = os.path.join(ROOT, "easy_cartography")

cfg = configparser.ConfigParser()
cfg.read(os.path.join(PLUGIN, "metadata.txt"), encoding="utf-8")
version = cfg["general"]["version"]

os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
out = os.path.join(ROOT, "dist", "easy_cartography-%s.zip" % version)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for folder, dirs, files in os.walk(PLUGIN):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if name.endswith(".pyc"):
                continue
            full = os.path.join(folder, name)
            z.write(full, os.path.relpath(full, ROOT))
print("Creado", out)
