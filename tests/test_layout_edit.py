import copy
import json
import os

import pytest
from ec_pkg import layout_edit as ed
from ec_pkg import templates, user_config

W, H = 420.0, 297.0


def test_fraction_roundtrip():
    r = (10.0, 20.0, 100.0, 50.0)
    assert ed.from_fractions(ed.to_fractions(r, W, H), W, H) == pytest.approx(r)


def test_clamp_inside_page_and_min_size():
    x, y, w, h = ed.clamp_rect((-30, 500, 2, 2), W, H)
    assert x == 0 and y + h <= H and w >= ed.MIN_SIZE and h >= ed.MIN_SIZE
    assert ed.clamp_rect((400, 280, 100, 100), W, H) == (320.0, 197.0, 100.0, 100.0)


def test_snap_move_to_margin_and_neighbor():
    others = [(200.0, 50.0, 100.0, 60.0)]
    rect, gx, gy = ed.snap_move((10.5, 52.0, 80.0, 30.0), others, W, H, threshold=3.0, margin=12.0)
    assert rect[0] == pytest.approx(12.0) and gx == [12.0]
    assert rect[1] == pytest.approx(50.0) and gy == [50.0]


def test_snap_move_far_does_not_snap():
    rect, gx, gy = ed.snap_move((60.0, 77.0, 80.0, 30.0), [], W, H, threshold=2.0, margin=12.0)
    assert rect == (60.0, 77.0, 80.0, 30.0) and not gx and not gy


def test_snap_right_edge_on_resize():
    rect, gx, _gy = ed.snap_resize((20.0, 20.0, 99.0, 40.0), "br", [(120.0, 100.0, 50.0, 50.0)], W, H, 2.0, 12.0)
    assert rect[2] == pytest.approx(100.0) and gx == [120.0]


def test_resize_rect_handles():
    assert ed.resize_rect((10, 10, 50, 40), "br", 5, 5) == (10, 10, 55, 45)
    assert ed.resize_rect((10, 10, 50, 40), "tl", 5, 5) == (15, 15, 45, 35)


def test_overlaps():
    assert ed.overlaps((0, 0, 10, 10), (5, 5, 10, 10))
    assert not ed.overlaps((0, 0, 10, 10), (10, 0, 10, 10))
    assert ed.overlaps((0, 0, 10, 10), (11, 0, 10, 10), gap=2.0)


def test_separate_moves_out_of_the_way():
    rects = {"map": (0, 0, W, H), "legend": (20.0, 20.0, 80.0, 60.0), "info": (30.0, 30.0, 80.0, 40.0)}
    new = ed.separate("info", rects, W, H)
    assert not ed.overlaps(new, rects["legend"])
    assert 0 <= new[0] and new[0] + new[2] <= W and 0 <= new[1] and new[1] + new[3] <= H


def test_separate_ignores_map():
    rects = {"map": (0, 0, W, H), "legend": (20.0, 20.0, 80.0, 60.0)}
    assert ed.separate("legend", rects, W, H) == rects["legend"]
    assert ed.separate("map", rects, W, H) == rects["map"]


def test_separate_without_room_keeps_position():
    rects = {"a": (0, 0, W, H / 2), "b": (0, H / 2, W, H / 2), "c": (10, 10, 100, 100)}
    assert ed.separate("c", rects, W, H) == rects["c"]


def test_apply_overrides_scales_with_page():
    spec = templates.build_spec("clasica", 420, 297, True)
    templates.apply_overrides(spec, {"legend": (0.1, 0.2, 0.3, 0.4), "inexistente": (0, 0, 1, 1)})
    assert spec.rects["legend"] == pytest.approx((42.0, 59.4, 126.0, 118.8))
    assert "inexistente" not in spec.rects
    spec_a4 = templates.build_spec("clasica", 297, 210, True)
    templates.apply_overrides(spec_a4, {"legend": (0.1, 0.2, 0.3, 0.4)})
    assert spec_a4.rects["legend"] == pytest.approx((29.7, 42.0, 89.1, 84.0))


def test_orientation_key():
    assert templates.orientation_key(420, 297) == "landscape"
    assert templates.orientation_key(297, 420) == "portrait"


def test_save_template_roundtrip(tmp_path):
    spec_l = templates.build_spec("clasica", 420, 297, True)
    spec_p = templates.build_spec("clasica", 297, 420, True)
    fr = {
        "landscape": {n: ed.to_fractions(r, 420, 297) for n, r in spec_l.rects.items()},
        "portrait": {n: ed.to_fractions(r, 297, 420) for n, r in spec_p.rects.items()},
    }
    path = user_config.save_template(str(tmp_path), "Mi diseño 1", fr, overlay=spec_l.overlay)
    assert os.path.basename(path) == "mi_dise_o_1.json"
    path2 = user_config.save_template(str(tmp_path), "Mi diseño 1", fr)
    assert path2 != path
    try:
        assert user_config.load_all(str(tmp_path)) == []
        assert "user_mi_dise_o_1" in templates.TEMPLATES
        spec = templates.build_spec("user_mi_dise_o_1", 420, 297, True)
        for name, rect in spec_l.rects.items():
            assert spec.rects[name] == pytest.approx(rect, abs=0.05 * 420)
    finally:
        templates.register_user_templates({})
    with open(path, encoding="utf-8") as fh:
        assert json.load(fh)["label"] == "Mi diseño 1"


def test_save_template_rejects_invalid(tmp_path):
    bad = {"landscape": {"map": (0, 0, 2.0, 1.0), "title": (0, 0, 0.5, 0.1)}}
    with pytest.raises(ValueError):
        user_config.save_template(str(tmp_path), "Malo", bad)
    assert copy.deepcopy(bad)
