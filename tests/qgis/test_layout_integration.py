"""Prueba de integración: requiere un entorno con QGIS 4 (Python de QGIS).

Ejecutar con el Python de QGIS, por ejemplo desde la consola OSGeo4W Shell:
    python -m pytest tests/qgis -q
Se omite automáticamente si ``qgis`` no está disponible.
"""
import os
import sys

import pytest

pytest.importorskip("qgis.core")

from qgis.core import (  # noqa: E402
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsRectangle,
    QgsVectorLayer,
)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from easy_cartography.layout_builder import create_layout  # noqa: E402
from easy_cartography.options import LayoutOptions  # noqa: E402


@pytest.fixture(scope="module")
def qgis_app():
    app = QgsApplication([], False)
    app.initQgis()
    yield app
    app.exitQgis()


@pytest.fixture()
def project(qgis_app):
    project = QgsProject()
    crs = QgsCoordinateReferenceSystem("EPSG:32719")
    project.setCrs(crs)
    layer = QgsVectorLayer("Polygon?crs=EPSG:32719", "Área de estudio", "memory")
    feat = QgsFeature()
    feat.setGeometry(QgsGeometry.fromRect(QgsRectangle(340000, 6290000, 350000, 6300000)))
    layer.dataProvider().addFeatures([feat])
    project.addMapLayer(layer)
    return project


@pytest.mark.parametrize("template", ["clasica", "moderna", "minimalista"])
@pytest.mark.parametrize("size,orient", [("A3", "auto"), ("A4", "portrait"), ("A0", "landscape")])
def test_creates_layout_in_manager(project, template, size, orient):
    extent = QgsRectangle(342000, 6292000, 348000, 6298000)
    opts = LayoutOptions(title="Prueba", template=template, page_size=size, orientation=orient,
                         author="Tester", source="Memoria")
    layout = create_layout(project, extent, project.crs(), opts)
    assert project.layoutManager().layoutByName(layout.name()) is layout
    ids = {item.id() for item in layout.items() if hasattr(item, "id")}
    assert "Mapa principal" in ids
    assert len(layout.items()) >= 6


def test_unique_names_and_crs_change(project):
    extent = QgsRectangle(342000, 6292000, 348000, 6298000)
    a = create_layout(project, extent, project.crs(), LayoutOptions(title="Mismo"))
    b = create_layout(project, extent, project.crs(), LayoutOptions(title="Mismo", crs_authid="EPSG:4674"))
    assert a.name() != b.name()
    main = [i for i in b.items() if getattr(i, "id", lambda: "")() == "Mapa principal"][0]
    assert main.crs().authid() == "EPSG:4674"


def test_legend_hides_layers_outside_area(project):
    far = QgsVectorLayer("Polygon?crs=EPSG:32719", "Lejos", "memory")
    feat = QgsFeature()
    feat.setGeometry(QgsGeometry.fromRect(QgsRectangle(500000, 6000000, 501000, 6001000)))
    far.dataProvider().addFeatures([feat])
    project.addMapLayer(far)
    extent = QgsRectangle(342000, 6292000, 348000, 6298000)
    layout = create_layout(project, extent, project.crs(), LayoutOptions(title="Leyenda"))
    names = [n.layer().name() for i in layout.items() if hasattr(i, "model")
             for n in i.model().rootGroup().findLayers()]
    assert "Área de estudio" in names
    assert "Lejos" not in names


def test_temporary_layout_is_not_registered(project):
    extent = QgsRectangle(342000, 6292000, 348000, 6298000)
    layout = create_layout(project, extent, project.crs(), LayoutOptions(title="Temporal"), register=False)
    assert project.layoutManager().layoutByName("Temporal") is None
    assert len(layout.items()) >= 6


def test_user_selected_layers(project):
    extent = QgsRectangle(342000, 6292000, 348000, 6298000)
    ids = [l.id() for l in project.mapLayers().values()][:1]
    opts = LayoutOptions(title="Capas", map_layer_ids=ids, legend_layer_ids=[])
    layout = create_layout(project, extent, project.crs(), opts, register=False)
    from qgis.core import QgsLayoutItemMap
    maps = [i for i in layout.items() if isinstance(i, QgsLayoutItemMap) and i.id() == "Mapa principal"] or \
           [i for i in layout.items() if isinstance(i, QgsLayoutItemMap)]
    assert any([l.id() for l in m.layers()] == ids for m in maps)
