# -*- coding: utf-8 -*-
"""Clase principal del plugin.

Flujo: el botón abre la interfaz; desde ella se dibuja el área (opcional, por defecto se usa la
vista actual), se ve una vista previa y, al crear, se pregunta si abrir la composición.
"""
import dataclasses
import os
import traceback

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsProject
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox

from . import user_config
from .dialog import EasyCartographyDialog
from .elements import LOG_TAG
from .exporter import export_layout
from .layout_builder import create_layout
from .map_tool import AreaSelectTool
from .options import EXPORT_NONE

PLUGIN_NAME = "Easy Cartography"


class EasyCartographyPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.canvas = iface.mapCanvas()
        self.action = None
        self.tool = None
        self.dialog = None
        self.config_folder = ""
        self._batch_opts = None   # opciones activas del modo lote
        self._batch_count = 0

    # -- QGIS --------------------------------------------------------------
    def initGui(self):  # noqa: N802
        base = QgsApplication.qgisSettingsDirPath()
        try:
            self.config_folder = user_config.ensure_dirs(base)
            for warning in user_config.load_all(base):
                QgsMessageLog.logMessage(warning, LOG_TAG, Qgis.MessageLevel.Warning)
        except OSError as exc:
            QgsMessageLog.logMessage("No se pudo preparar la carpeta de usuario: %s" % exc, LOG_TAG)

        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.svg"))
        self.action = QAction(icon, "Easy Cartography: crear cartografía", self.iface.mainWindow())
        self.action.triggered.connect(self._open_dialog)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&" + PLUGIN_NAME, self.action)

        self.tool = AreaSelectTool(self.canvas)
        self.tool.areaSelected.connect(self._on_area)
        self.tool.cancelled.connect(self._on_cancel)
        self.tool.deactivated.connect(self._on_tool_deactivated)

    def unload(self):
        if self.dialog is not None:
            self.dialog.close()
            self.dialog = None
        if self.tool is not None and self.canvas.mapTool() is self.tool:
            self.canvas.unsetMapTool(self.tool)
        if self.action is not None:
            self.iface.removeToolBarIcon(self.action)
            self.iface.removePluginMenu("&" + PLUGIN_NAME, self.action)
        self.tool = None
        self.action = None

    # -- diálogo ---------------------------------------------------------------
    def _open_dialog(self, *_):
        if self.dialog is not None:          # ya está abierto: traerlo al frente
            self.dialog.show()
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        self._end_batch(silent=True)
        dlg = EasyCartographyDialog(self.canvas, QgsProject.instance(), self.config_folder,
                                    self.iface.mainWindow())
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dlg.selectAreaRequested.connect(self._start_selection)
        dlg.accepted.connect(self._on_accepted)
        dlg.finished.connect(self._on_finished)
        self.dialog = dlg
        dlg.show()

    def _on_finished(self, *_):
        self.dialog = None

    def _show_dialog(self):
        if self.dialog is not None:
            self.dialog.show()
            self.dialog.raise_()
            self.dialog.activateWindow()

    # -- selección de área ---------------------------------------------------------
    def _start_selection(self):
        if self.dialog is not None:
            self.dialog.hide()
        self.canvas.setMapTool(self.tool)
        self.iface.messageBar().pushInfo(
            PLUGIN_NAME, "Arrastra un rectángulo sobre el mapa para definir el área (Esc para volver).")

    def _on_area(self, rect):
        crs = self.canvas.mapSettings().destinationCrs()
        if self._batch_opts is not None:
            self._batch_count += 1
            opts = dataclasses.replace(self._batch_opts, title="%s – área %d" % (
                self._batch_opts.title, self._batch_count))
            self._build(rect, crs, opts)
            return
        self.canvas.unsetMapTool(self.tool)
        if self.dialog is not None:
            self.dialog.set_extent(rect, crs, drawn=True)
            self._show_dialog()

    def _on_cancel(self):
        """Esc durante la selección."""
        if self._batch_opts is not None:
            self._end_batch()
        self.canvas.unsetMapTool(self.tool)
        self._show_dialog()

    def _on_tool_deactivated(self):
        """El usuario cambió de herramienta mientras elegía el área: devolver el diálogo."""
        if self._batch_opts is not None:
            self._end_batch()
        elif self.dialog is not None and not self.dialog.isVisible():
            self._show_dialog()

    def _end_batch(self, silent=False):
        if self._batch_opts is not None and not silent:
            self.iface.messageBar().pushInfo(PLUGIN_NAME, "Modo lote finalizado (%d composiciones)."
                                             % self._batch_count)
        self._batch_opts = None
        self._batch_count = 0

    # -- creación --------------------------------------------------------------
    def _on_accepted(self):
        dlg = self.dialog
        if dlg is None:
            return
        opts, rect, crs, batch = dlg.options(), dlg.area_rect(), dlg.area_crs(), dlg.batch.isChecked()
        layout, note = self._build(rect, crs, opts)
        if layout is None:
            return
        if batch:
            self._batch_opts = opts
            self._batch_count = 1
            self.canvas.setMapTool(self.tool)
            self.iface.messageBar().pushInfo(
                PLUGIN_NAME, "Modo lote activo: dibuja otra área para crear otra composición. Esc termina.")
        else:
            self._ask_open(layout, note)

    def _build(self, rect, crs, opts):
        try:
            layout = create_layout(QgsProject.instance(), rect, crs, opts)
        except Exception as exc:  # noqa: BLE001
            QgsMessageLog.logMessage(traceback.format_exc(), LOG_TAG, Qgis.MessageLevel.Critical)
            self.iface.messageBar().pushCritical(PLUGIN_NAME, "No se pudo crear la cartografía: %s" % exc)
            return None, ""
        note = ""
        if opts.export_format != EXPORT_NONE:
            ok, detail = export_layout(layout, opts.export_format, opts.export_dir, opts.export_dpi)
            note = ("Exportada a: %s" % detail) if ok else ("No se pudo exportar: %s" % detail)
        if self._batch_opts is not None:
            self.iface.messageBar().pushSuccess(PLUGIN_NAME, "Composición «%s» creada. %s" % (layout.name(), note))
        return layout, note

    def _ask_open(self, layout, note):
        box = QMessageBox(self.iface.mainWindow())
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(PLUGIN_NAME)
        text = "La composición «%s» se creó y quedó guardada en el administrador de composiciones." % layout.name()
        if note:
            text += "\n\n" + note
        box.setText(text + "\n\n¿Quieres abrirla en el diseñador?")
        open_btn = box.addButton("Abrir en el diseñador", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cerrar", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(open_btn)
        box.exec()
        if box.clickedButton() is open_btn:
            self.iface.openLayoutDesigner(layout)
