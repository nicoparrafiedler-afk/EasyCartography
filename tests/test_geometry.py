from ec_pkg import geometry


def test_page_dimensions_auto():
    assert geometry.page_dimensions("A3", "auto", 1.5) == (420.0, 297.0)
    assert geometry.page_dimensions("A3", "auto", 0.7) == (297.0, 420.0)


def test_page_dimensions_forced():
    assert geometry.page_dimensions("A4", "portrait") == (210.0, 297.0)
    assert geometry.page_dimensions("A4", "landscape") == (297.0, 210.0)


def test_nice_interval():
    assert geometry.nice_interval(1000, 4) == 500
    assert geometry.nice_interval(900, 4) == 500
    assert geometry.nice_interval(100, 4) == 50
    assert geometry.nice_interval(0) == 1.0


def test_nice_interval_degrees():
    assert geometry.nice_interval(0.3, 4) == 0.1
    assert geometry.nice_interval(2.0, 4) == 0.5


def test_annotation_precision():
    assert geometry.annotation_precision(500) == 0
    assert geometry.annotation_precision(1) == 0
    assert geometry.annotation_precision(0.5) == 1
    assert geometry.annotation_precision(0.02) == 2
    assert geometry.annotation_precision(0) == 0


def test_round_scale_never_shrinks():
    for s in (900, 1234, 4900, 7777, 26000, 120000):
        assert geometry.round_scale(s) >= s * (1 - 1e-6)


def test_round_scale_values():
    assert geometry.round_scale(4300) == 5000
    assert geometry.round_scale(10000) == 10000
    assert geometry.round_scale(10001) == 20000


def test_scale_factor_bounds():
    assert geometry.scale_factor(297, 210) == 1.0
    assert geometry.scale_factor(1189, 841) == 4.0
