# -*- coding: utf-8 -*-
"""Plantillas y estilos del usuario en JSON (sin dependencias de QGIS).

Carpeta: <perfil de QGIS>/easy_cartography/{templates,styles}/*.json
"""
import json
import os
import re

from . import styles, templates

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

EXAMPLE_TEMPLATE = {
    "key": "informe",
    "label": "Informe institucional (ejemplo)",
    "map_frame": True,
    "title_band": True,
    "overlay": [],
    "landscape": {
        "title": [0.03, 0.03, 0.94, 0.10],
        "map": [0.03, 0.15, 0.70, 0.82],
        "overview": [0.75, 0.15, 0.22, 0.17],
        "north": [0.82, 0.34, 0.08, 0.10],
        "legend": [0.75, 0.46, 0.22, 0.30],
        "scalebar": [0.75, 0.78, 0.22, 0.07],
        "info": [0.75, 0.86, 0.22, 0.11],
    },
    "portrait": {
        "title": [0.05, 0.03, 0.90, 0.08],
        "map": [0.05, 0.13, 0.90, 0.60],
        "legend": [0.05, 0.75, 0.40, 0.20],
        "north": [0.50, 0.75, 0.08, 0.06],
        "scalebar": [0.50, 0.83, 0.20, 0.05],
        "info": [0.62, 0.75, 0.33, 0.20],
    },
}

EXAMPLE_STYLE = {
    "key": "institucional",
    "label": "Institucional (ejemplo)",
    "font_family": "Arial",
    "page_bg": "#ffffff",
    "text": "#222222",
    "title_bg": "#005b4f",
    "title_text": "#ffffff",
    "panel_fill": "#ffffff",
    "panel_alpha": 255,
    "frame": "#005b4f",
    "accent": "#e07a1f",
}


def config_dir(base):
    return os.path.join(base, "easy_cartography")


def ensure_dirs(base):
    """Crea las carpetas y deja ejemplos con extensión .json.example (no se cargan)."""
    root = config_dir(base)
    for name, example in (("templates", EXAMPLE_TEMPLATE), ("styles", EXAMPLE_STYLE)):
        folder = os.path.join(root, name)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "ejemplo.json.example")
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(example, fh, ensure_ascii=False, indent=2)
    return root


def save_template(base, label, rects_by_orientation, overlay=(), map_frame=True, grid_inside=False,
                  title_band=True):
    """Guarda una plantilla de usuario. ``rects_by_orientation``: {"landscape": {nombre: fracciones}, ...}.

    Devuelve la ruta escrita. Lanza ValueError si los datos no son válidos.
    """
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or "plantilla"
    data = {"key": slug, "label": label, "map_frame": map_frame, "title_band": title_band,
            "grid_inside": grid_inside, "overlay": sorted(overlay)}
    for orient, rects in rects_by_orientation.items():
        data[orient] = {name: [round(v, 4) for v in fr] for name, fr in rects.items()}
    problems = templates.validate_user_template(data)
    if problems:
        raise ValueError("; ".join(problems))
    folder = os.path.join(config_dir(base), "templates")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, slug + ".json")
    n = 2
    while os.path.exists(path):
        data["key"] = "%s_%d" % (slug, n)
        path = os.path.join(folder, "%s_%d.json" % (slug, n))
        n += 1
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return path


def _read_json_files(folder):
    if not os.path.isdir(folder):
        return
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(".json"):
            path = os.path.join(folder, name)
            try:
                with open(path, encoding="utf-8") as fh:
                    yield name, json.load(fh), None
            except (OSError, ValueError) as exc:
                yield name, None, str(exc)


def _style_from_dict(data):
    base = styles.STYLES[styles.DEFAULT_STYLE]
    problems = []
    if not data.get("key") or not data.get("label"):
        return None, ["faltan 'key' o 'label'"]
    values = {}
    for field_name in ("page_bg", "text", "title_text", "panel_fill", "frame", "accent"):
        v = data.get(field_name, getattr(base, field_name))
        if not isinstance(v, str) or not _HEX.match(v):
            problems.append("'%s' debe ser un color #rrggbb" % field_name)
        values[field_name] = v
    title_bg = data.get("title_bg", base.title_bg)
    if title_bg is not None and (not isinstance(title_bg, str) or not _HEX.match(title_bg)):
        problems.append("'title_bg' debe ser un color #rrggbb o null")
    alpha = data.get("panel_alpha", base.panel_alpha)
    if not isinstance(alpha, int) or not 0 <= alpha <= 255:
        problems.append("'panel_alpha' debe ser un entero 0-255")
    if problems:
        return None, problems
    key = "user_" + str(data["key"])
    return styles.CartoStyle(key=key, label=str(data["label"]),
                             font_family=str(data.get("font_family", base.font_family)),
                             title_bg=title_bg, panel_alpha=alpha, **values), []


def load_all(base):
    """Carga y registra plantillas y estilos de usuario. Devuelve la lista de advertencias."""
    root = config_dir(base)
    warnings = []

    loaded_t = {}
    for name, data, err in _read_json_files(os.path.join(root, "templates")):
        if err:
            warnings.append("plantilla %s: %s" % (name, err))
            continue
        problems = templates.validate_user_template(data)
        if problems:
            warnings.append("plantilla %s: %s" % (name, "; ".join(problems)))
            continue
        loaded_t["user_" + str(data["key"])] = {"label": str(data["label"]), "data": data}
    templates.register_user_templates(loaded_t)

    loaded_s = {}
    for name, data, err in _read_json_files(os.path.join(root, "styles")):
        if err:
            warnings.append("estilo %s: %s" % (name, err))
            continue
        style, problems = _style_from_dict(data)
        if problems:
            warnings.append("estilo %s: %s" % (name, "; ".join(problems)))
            continue
        loaded_s[style.key] = style
    styles.register_user_styles(loaded_s)
    return warnings
