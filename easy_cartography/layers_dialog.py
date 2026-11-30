# -*- coding: utf-8 -*-
"""Prompt para elegir qué capas se muestran en el mapa y cuáles en la leyenda."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

CHECKED = Qt.CheckState.Checked
UNCHECKED = Qt.CheckState.Unchecked


def project_layers(project):
    """Capas del proyecto en el orden de dibujo del panel de capas."""
    return list(project.layerTreeRoot().layerOrder())


def default_selection(project):
    """Por defecto: las capas hoy visibles, tanto en el mapa como en la leyenda."""
    tree = project.layerTreeRoot()
    ids = []
    for layer in project_layers(project):
        node = tree.findLayer(layer.id())
        if node is not None and node.isVisible():
            ids.append(layer.id())
    return ids, list(ids)


class LayersDialog(QDialog):
    def __init__(self, project, map_ids, legend_ids, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Easy Cartography – Capas")
        self._layers = project_layers(project)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Elige qué capas se dibujan en el mapa y cuáles aparecen en la leyenda."))

        self.table = QTableWidget(len(self._layers), 3)
        self.table.setHorizontalHeaderLabels(["Capa", "Mapa", "Leyenda"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        map_set, legend_set = set(map_ids or []), set(legend_ids or [])
        for row, layer in enumerate(self._layers):
            name = QTableWidgetItem(layer.name())
            name.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row, 0, name)
            for col, chosen in ((1, map_set), (2, legend_set)):
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                item.setCheckState(CHECKED if layer.id() in chosen else UNCHECKED)
                self.table.setItem(row, col, item)
        self.table.setMinimumHeight(220)
        v.addWidget(self.table, 1)

        row_btn = QHBoxLayout()
        for text, col, state in (("Mapa: todas", 1, CHECKED), ("Mapa: ninguna", 1, UNCHECKED),
                                 ("Leyenda: todas", 2, CHECKED), ("Leyenda: ninguna", 2, UNCHECKED)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, c=col, s=state: self._set_column(c, s))
            row_btn.addWidget(b)
        b_same = QPushButton("Leyenda = mapa")
        b_same.clicked.connect(self._legend_like_map)
        row_btn.addWidget(b_same)
        v.addLayout(row_btn)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(560, 420)

    def _set_column(self, col, state):
        for row in range(self.table.rowCount()):
            self.table.item(row, col).setCheckState(state)

    def _legend_like_map(self):
        for row in range(self.table.rowCount()):
            self.table.item(row, 2).setCheckState(self.table.item(row, 1).checkState())

    def _ids(self, col):
        return [self._layers[r].id() for r in range(self.table.rowCount())
                if self.table.item(r, col).checkState() == CHECKED]

    def map_ids(self):
        return self._ids(1)

    def legend_ids(self):
        return self._ids(2)
