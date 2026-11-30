import copy

import pytest
from ec_pkg import templates, user_config


def _check_inside(spec, w, h):
    for name, (x, y, rw, rh) in spec.rects.items():
        assert rw > 0 and rh > 0, name
        assert x >= -1e-6 and y >= -1e-6, name
        assert x + rw <= w + 1e-6, "%s sale por la derecha" % name
        assert y + rh <= h + 1e-6, "%s sale por abajo" % name


@pytest.mark.parametrize("template", ["clasica", "moderna", "minimalista"])
@pytest.mark.parametrize("size", [(420, 297), (297, 420), (841, 594), (210, 297)])
@pytest.mark.parametrize("overview", [True, False])
@pytest.mark.parametrize("logo", [True, False])
def test_rects_inside_page(template, size, overview, logo):
    w, h = size
    spec = templates.build_spec(template, w, h, overview, logo)
    _check_inside(spec, w, h)
    assert "map" in spec.rects and "title" in spec.rects
    assert ("logo" in spec.rects) == logo


def test_logo_does_not_overlap_title():
    spec = templates.build_spec("clasica", 420, 297, True, True)
    tx, _ty, tw, _th = spec.rects["title"]
    lx, _ly, _lw, _lh = spec.rects["logo"]
    assert tx + tw <= lx


def test_user_template_roundtrip():
    data = copy.deepcopy(user_config.EXAMPLE_TEMPLATE)
    assert templates.validate_user_template(data) == []
    templates.register_user_templates({"user_informe": {"label": data["label"], "data": data}})
    try:
        assert "user_informe" in templates.TEMPLATES
        for w, h in ((420, 297), (297, 420)):
            spec = templates.build_spec("user_informe", w, h, True, True)
            _check_inside(spec, w, h)
            assert "logo" in spec.rects
    finally:
        templates.register_user_templates({})
    assert "user_informe" not in templates.TEMPLATES


def test_user_template_cannot_override_builtin():
    data = copy.deepcopy(user_config.EXAMPLE_TEMPLATE)
    templates.register_user_templates({"clasica": {"label": "x", "data": data}})
    assert templates.TEMPLATES["clasica"] != "x"


@pytest.mark.parametrize("mutate,expected", [
    (lambda d: d.pop("key"), "key"),
    (lambda d: d["landscape"].pop("map"), "map"),
    (lambda d: d["landscape"].update(map=[0.5, 0.5, 0.9, 0.9]), "map"),
    (lambda d: d["landscape"].update(foo=[0, 0, 0.1, 0.1]), "foo"),
    (lambda d: d["landscape"].update(info=[0, 0]), "info"),
])
def test_user_template_validation_errors(mutate, expected):
    data = copy.deepcopy(user_config.EXAMPLE_TEMPLATE)
    mutate(data)
    problems = templates.validate_user_template(data)
    assert problems and any(expected in p for p in problems)


@pytest.mark.parametrize("template", ["clasica", "minimalista"])
@pytest.mark.parametrize("size", [(420, 297), (297, 420)])
def test_inset_overlays_clear_of_grid_frame(template, size):
    w, h = size
    spec = templates.build_spec(template, w, h, True)
    pad = 7.0
    mx, my, mw, mh = spec.rects["map"]
    templates.inset_overlays(spec, pad)
    for name in spec.overlay & {"overview", "legend"}:
        x, y, rw, rh = spec.rects[name]
        if name in spec.rects and mx <= x <= mx + mw:   # estaba sobre el mapa
            assert x >= mx + pad - 1e-6 and y >= my + pad - 1e-6
            assert x + rw <= mx + mw - pad + 1e-6 and y + rh <= my + mh - pad + 1e-6
