import json
import os

from ec_pkg import styles, templates, user_config


def _write(folder, name, data):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
        if isinstance(data, str):
            fh.write(data)
        else:
            json.dump(data, fh)


def test_ensure_dirs_writes_examples_not_loaded(tmp_path):
    root = user_config.ensure_dirs(str(tmp_path))
    assert os.path.isfile(os.path.join(root, "templates", "ejemplo.json.example"))
    assert user_config.load_all(str(tmp_path)) == []
    assert "user_informe" not in templates.TEMPLATES


def test_load_valid_and_invalid(tmp_path):
    root = user_config.config_dir(str(tmp_path))
    _write(os.path.join(root, "templates"), "ok.json", user_config.EXAMPLE_TEMPLATE)
    _write(os.path.join(root, "templates"), "roto.json", "{no es json")
    _write(os.path.join(root, "styles"), "ok.json", user_config.EXAMPLE_STYLE)
    bad = dict(user_config.EXAMPLE_STYLE, key="malo", frame="rojo")
    _write(os.path.join(root, "styles"), "malo.json", bad)
    try:
        warnings = user_config.load_all(str(tmp_path))
        assert len(warnings) == 2
        assert "user_informe" in templates.TEMPLATES
        assert "user_institucional" in styles.STYLES
        assert "user_malo" not in styles.STYLES
        assert styles.STYLES["user_institucional"].title_bg == "#005b4f"
    finally:
        templates.register_user_templates({})
        styles.register_user_styles({})
    assert "user_institucional" not in styles.STYLES


def test_style_null_title_band(tmp_path):
    root = user_config.config_dir(str(tmp_path))
    _write(os.path.join(root, "styles"), "s.json", dict(user_config.EXAMPLE_STYLE, key="sinbanda", title_bg=None))
    try:
        assert user_config.load_all(str(tmp_path)) == []
        assert styles.STYLES["user_sinbanda"].title_bg is None
    finally:
        styles.register_user_styles({})
