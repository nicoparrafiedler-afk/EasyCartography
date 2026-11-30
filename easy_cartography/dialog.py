# -*- coding: utf-8 -*-
"""Diálogo principal: se abre primero; desde él se elige el área y se ve una vista previa."""
import dataclasses
import traceback

from qgis.core import Qgis, QgsApplication, QgsLayoutExporter, QgsMessageLog, QgsRectangle, QgsSettings
from qgis.PyQt.QtCore import QElapsedTimer, QSize, Qt, QTimer, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices, QPixmap
from qgis.PyQt.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import user_config
from .geometry import PAGE_SIZES_MM
from .layers_dialog import LayersDialog, default_selection
from .layout_builder import create_layout
from .options import (
    CRS_PRESETS,
    EXPORT_NONE,
    LEGEND_ALL,
    LEGEND_VISIBLE,
    LEGEND_VISIBLE_IN_AREA,
    LayoutOptions,
)
from .preview import LayoutPreview
from .styles import DEFAULT_STYLE, STYLES
from .templates import DEFAULT_TEMPLATE, TEMPLATES

_S = "EasyCartography/"
LOG_TAG = "Easy Cartography"
SLOW_RENDER_MS = 3000     # si la vista real tarda más, se desactiva la actualización automática
PREVIEW_WIDTH_PX = 1000

ORIENTATIONS = [("auto", "Automática (según el área)"), ("landscape", "Horizontal"), ("portrait", "Vertical")]
LEGEND_MODES = [(LEGEND_VISIBLE_IN_AREA, "Solo capas visibles que tocan el área"),
                (LEGEND_VISIBLE, "Todas las capas visibles"),
                (LEGEND_ALL, "Todas las capas del proyecto")]
EXPORTS = [(EXPORT_NONE, "No exportar"), ("pdf", "PDF"), ("png", "PNG"), ("jpg", "JPG")]


class ImageView(QLabel):
    """Muestra una imagen escalada al tamaño disponible, conservando la proporción."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pix = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(280, 250)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setText("Pulsa «Actualizar» para ver cómo quedará la cartografía con tus capas.")
        self.setWordWrap(True)

    def set_image(self, image):
        self._pix = QPixmap.fromImage(image)
        self._rescale()

    def clear_image(self, text):
        self._pix = None
        self.setPixmap(QPixmap())
        self.setText(text)

    def _rescale(self):
        if self._pix is not None:
            self.setPixmap(self._pix.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._rescale()


class EasyCartographyDialog(QDialog):
    selectAreaRequested = pyqtSignal()   # el usuario quiere dibujar el área en el mapa

    def __init__(self, canvas, project, config_folder="", parent=None, ask_layers=True):
        super().__init__(parent)
        self._ask_layers = ask_layers
        self._shown_once = False
        self._map_ids, self._legend_ids = default_selection(project)
        self.setWindowTitle("Easy Cartography")
        self._canvas = canvas
        self._project = project
        self._config_folder = config_folder
        self._extent = QgsRectangle(canvas.extent())
        self._crs = canvas.mapSettings().destinationCrs()
        self._drawn = False
        self._dirty = True
        s = QgsSettings()

        outer = QVBoxLayout(self)
        body = QHBoxLayout()
        outer.addLayout(body, 1)

        # Columna izquierda con desplazamiento (scroll) para pantallas pequeñas
        left_widget = QWidget()
        left = QVBoxLayout(left_widget)
        left.setContentsMargins(0, 0, 8, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(left_widget)
        scroll.setMinimumWidth(430)
        body.addWidget(scroll, 3)

        # --- área
        box_area = QGroupBox("Área")
        v_area = QVBoxLayout(box_area)
        self.area_label = QLabel()
        self.area_label.setWordWrap(True)
        v_area.addWidget(self.area_label)
        row_area = QHBoxLayout()
        self.b_draw = QPushButton("Dibujar área en el mapa")
        self.b_draw.clicked.connect(self.selectAreaRequested.emit)
        self.b_canvas = QPushButton("Usar vista actual del mapa")
        self.b_canvas.clicked.connect(self.use_canvas_extent)
        row_area.addWidget(self.b_draw)
        row_area.addWidget(self.b_canvas)
        v_area.addLayout(row_area)
        left.addWidget(box_area)

        # --- textos
        box_txt = QGroupBox("Textos y logo")
        f1 = QFormLayout(box_txt)
        self.title = QLineEdit(s.value(_S + "title", "Mi cartografía"))
        self.subtitle = QLineEdit()
        self.author = QLineEdit(s.value(_S + "author", ""))
        self.source = QLineEdit(s.value(_S + "source", ""))
        self.logo = QLineEdit(s.value(_S + "logo", ""))
        self.logo.setPlaceholderText("Opcional: imagen PNG/SVG/JPG")
        b_logo = QPushButton("…")
        b_logo.setMaximumWidth(30)
        b_logo.clicked.connect(self._pick_logo)
        row_logo = QHBoxLayout()
        row_logo.addWidget(self.logo)
        row_logo.addWidget(b_logo)
        f1.addRow("Título", self.title)
        f1.addRow("Subtítulo", self.subtitle)
        f1.addRow("Elaboración", self.author)
        f1.addRow("Fuente de datos", self.source)
        f1.addRow("Logo", row_logo)
        left.addWidget(box_txt)

        # --- formato
        box_fmt = QGroupBox("Formato")
        f2 = QFormLayout(box_fmt)
        self.page = QComboBox()
        for name, (a, b) in PAGE_SIZES_MM.items():
            self.page.addItem("%s (%g × %g mm)" % (name, min(a, b), max(a, b)), name)
        self._select(self.page, s.value(_S + "page", "A3"))
        self.orient = self._combo(ORIENTATIONS, s.value(_S + "orient", "auto"))
        self.template = QComboBox()
        for key, label in TEMPLATES.items():
            self.template.addItem(label, key)
        self._select(self.template, s.value(_S + "template", DEFAULT_TEMPLATE))
        self.style = QComboBox()
        for key, st in STYLES.items():
            self.style.addItem(st.label, key)
        self._select(self.style, s.value(_S + "style", DEFAULT_STYLE))
        self.crs = self._combo([(a, label) for label, a in CRS_PRESETS], s.value(_S + "crs", ""))
        f2.addRow("Tamaño de hoja", self.page)
        f2.addRow("Orientación", self.orient)
        f2.addRow("Plantilla", self.template)
        f2.addRow("Estilo", self.style)
        f2.addRow("CRS del mapa", self.crs)
        b_cfg = QPushButton("Abrir carpeta de plantillas y estilos propios")
        b_cfg.setEnabled(bool(config_folder))
        b_cfg.clicked.connect(self._open_config)
        f2.addRow(b_cfg)
        left.addWidget(box_fmt)

        # --- escala
        box_sc = QGroupBox("Escala")
        f3 = QFormLayout(box_sc)
        self.scale_mode = QComboBox()
        self.scale_mode.addItem("Ajustar al área seleccionada", "fit")
        self.scale_mode.addItem("Escala fija", "fixed")
        self.scale_value = QDoubleSpinBox()
        self.scale_value.setRange(1, 1e9)
        self.scale_value.setDecimals(0)
        self.scale_value.setPrefix("1 : ")
        self.scale_value.setValue(float(s.value(_S + "scale", 10000)))
        self.round = QCheckBox("Redondear a una escala estándar (1:5.000, 1:10.000, 1:25.000…)")
        self.round.setChecked(s.value(_S + "round", True, type=bool))
        f3.addRow("Modo", self.scale_mode)
        f3.addRow("Escala", self.scale_value)
        f3.addRow(self.round)
        self.scale_mode.currentIndexChanged.connect(self._sync_scale)
        self._sync_scale()
        left.addWidget(box_sc)

        # --- elementos
        box_el = QGroupBox("Elementos")
        v_el = QVBoxLayout(box_el)
        h = QHBoxLayout()
        self.chk = {}
        for key, label in (("grid", "Cuadrícula"), ("overview", "Ubicación"), ("legend", "Leyenda"),
                           ("scalebar", "Escala gráfica"), ("north", "Norte"), ("info", "Info")):
            c = QCheckBox(label)
            c.setChecked(s.value(_S + "show_" + key, True, type=bool))
            self.chk[key] = c
            h.addWidget(c)
        v_el.addLayout(h)
        self.legend_mode = self._combo(LEGEND_MODES, s.value(_S + "legend_mode", LEGEND_VISIBLE_IN_AREA))
        f_leg = QFormLayout()
        f_leg.addRow("Leyenda", self.legend_mode)
        v_el.addLayout(f_leg)
        self.b_layers = QPushButton()
        self.b_layers.clicked.connect(self.choose_layers)
        v_el.addWidget(self.b_layers)
        self._refresh_layers_button()
        left.addWidget(box_el)

        # --- exportación
        box_ex = QGroupBox("Exportar al crear")
        f4 = QFormLayout(box_ex)
        self.export_fmt = self._combo(EXPORTS, s.value(_S + "export_fmt", EXPORT_NONE))
        self.export_dpi = QSpinBox()
        self.export_dpi.setRange(72, 1200)
        self.export_dpi.setSuffix(" dpi")
        self.export_dpi.setValue(int(s.value(_S + "export_dpi", 300)))
        self.export_dir = QLineEdit(s.value(_S + "export_dir", ""))
        b_dir = QPushButton("…")
        b_dir.setMaximumWidth(30)
        b_dir.clicked.connect(self._pick_dir)
        row_dir = QHBoxLayout()
        row_dir.addWidget(self.export_dir)
        row_dir.addWidget(b_dir)
        f4.addRow("Formato", self.export_fmt)
        f4.addRow("Resolución", self.export_dpi)
        f4.addRow("Carpeta", row_dir)
        left.addWidget(box_ex)

        self.batch = QCheckBox("Modo lote: seguir dibujando áreas con estos ajustes (una composición por área)")
        left.addWidget(self.batch)
        left.addStretch(1)

        # --- columna derecha: pestañas con el diseño editable y la vista real
        self.tabs = QTabWidget()
        body.addWidget(self.tabs, 2)

        tab_design = QWidget()
        v_d = QVBoxLayout(tab_design)
        v_d.addWidget(QLabel("Arrastra para mover; esquinas para cambiar el tamaño"))
        self.preview = LayoutPreview()
        v_d.addWidget(self.preview, 1)
        self.auto_adjust = QCheckBox("Autoajuste (imanes, sin solapes, leyenda a su contenido)")
        self.auto_adjust.setChecked(s.value(_S + "auto_adjust", True, type=bool))
        v_d.addWidget(self.auto_adjust)
        row_edit = QHBoxLayout()
        self.b_reset = QPushButton("Restablecer posiciones")
        self.b_reset.clicked.connect(self.preview.reset_overrides)
        b_save_tpl = QPushButton("Guardar como plantilla…")
        b_save_tpl.clicked.connect(self._save_template)
        row_edit.addWidget(self.b_reset)
        row_edit.addWidget(b_save_tpl)
        v_d.addLayout(row_edit)
        self.tabs.addTab(tab_design, "Diseño")

        tab_real = QWidget()
        v_r = QVBoxLayout(tab_real)
        self.image = ImageView()
        v_r.addWidget(self.image, 1)
        row_real = QHBoxLayout()
        self.b_refresh = QPushButton("Actualizar")
        self.b_refresh.clicked.connect(self._render_real)
        self.chk_auto_refresh = QCheckBox("Actualizar automáticamente")
        self.chk_auto_refresh.setChecked(s.value(_S + "auto_refresh", True, type=bool))
        row_real.addWidget(self.b_refresh)
        row_real.addWidget(self.chk_auto_refresh)
        row_real.addStretch(1)
        v_r.addLayout(row_real)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        v_r.addWidget(self.status)
        self.tabs.addTab(tab_real, "Vista real")

        # --- botones
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Crear cartografía")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)

        # --- cableado
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(700)
        self._timer.timeout.connect(self._render_real)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.template.currentIndexChanged.connect(self._on_template_changed)
        for combo in (self.page, self.orient, self.style, self.crs, self.legend_mode, self.scale_mode):
            combo.currentIndexChanged.connect(self._on_option_changed)
        for chk in list(self.chk.values()) + [self.round, self.auto_adjust]:
            chk.toggled.connect(self._on_option_changed)
        for edit in (self.title, self.subtitle, self.author, self.source, self.logo):
            edit.editingFinished.connect(self._on_option_changed)
        self.scale_value.editingFinished.connect(self._on_option_changed)
        self.preview.changed.connect(self._on_option_changed)

        self._refresh_area_label()
        self._update_preview()
        self._sync_auto()
        self._fit_to_screen()
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(1)     # la vista real es la pestaña por defecto
        self.tabs.blockSignals(False)

    # -- capas ------------------------------------------------------------------
    def _refresh_layers_button(self):
        self.b_layers.setText("Capas: %d en el mapa, %d en la leyenda… (cambiar)"
                              % (len(self._map_ids), len(self._legend_ids)))

    def choose_layers(self):
        dlg = LayersDialog(self._project, self._map_ids, self._legend_ids, self)
        if dlg.exec():
            self._map_ids, self._legend_ids = dlg.map_ids(), dlg.legend_ids()
            self._refresh_layers_button()
            self._on_option_changed()
            return True
        return False

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        if not self._shown_once:
            self._shown_once = True
            QTimer.singleShot(0, self._first_show)

    def _first_show(self):
        if self._ask_layers:
            self.choose_layers()
        if self._dirty and self._real_tab_visible():
            self._render_real()

    # -- área -------------------------------------------------------------------
    def area_rect(self):
        return QgsRectangle(self._extent)

    def area_crs(self):
        return self._crs

    def set_extent(self, rect, crs=None, drawn=True):
        self._extent = QgsRectangle(rect)
        if crs is not None:
            self._crs = crs
        self._drawn = drawn
        self._refresh_area_label()
        self._on_option_changed()

    def use_canvas_extent(self):
        self.set_extent(self._canvas.extent(), self._canvas.mapSettings().destinationCrs(), drawn=False)

    def _refresh_area_label(self):
        size = "%.0f × %.0f" % (self._extent.width(), self._extent.height())
        if self._drawn:
            self.area_label.setText("Área dibujada: %s unidades de mapa (%s)." % (size, self._crs.authid()))
        else:
            self.area_label.setText("Aún no dibujas un área: se usa la vista actual del mapa (%s, %s). "
                                    "Pulsa «Dibujar área en el mapa» para elegir otra." % (size, self._crs.authid()))

    @property
    def _aspect(self):
        return self._extent.width() / self._extent.height() if self._extent.height() else 1.0

    # -- vista real ---------------------------------------------------------------
    def _real_tab_visible(self):
        return self.tabs.currentIndex() == 1

    def _on_option_changed(self, *_):
        self._dirty = True
        self._update_preview()
        self._sync_auto()
        if self._real_tab_visible() and self.chk_auto_refresh.isChecked():
            self._timer.start()

    def _on_tab_changed(self, index):
        if index == 1 and self._dirty:
            self._render_real()

    def _render_real(self):
        """Genera una composición temporal (sin guardarla) y la muestra como imagen."""
        self._timer.stop()
        clock = QElapsedTimer()
        clock.start()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            opts = dataclasses.replace(self.options(), export_format=EXPORT_NONE)
            layout = create_layout(self._project, QgsRectangle(self._extent), self._crs, opts, register=False)
            page_size = layout.pageCollection().page(0).pageSize()
            width = PREVIEW_WIDTH_PX
            height = max(1, round(width * page_size.height() / page_size.width()))
            image = QgsLayoutExporter(layout).renderPageToImage(0, QSize(width, height))
            self.image.set_image(image)
            self._dirty = False
            elapsed = clock.elapsed()
            msg = "Vista real actualizada (%.1f s)." % (elapsed / 1000.0)
            if elapsed > SLOW_RENDER_MS and self.chk_auto_refresh.isChecked():
                self.chk_auto_refresh.setChecked(False)
                msg += " El render es lento: desactivé la actualización automática; usa «Actualizar»."
            self.status.setText(msg)
        except Exception as exc:  # noqa: BLE001
            QgsMessageLog.logMessage(traceback.format_exc(), LOG_TAG, Qgis.MessageLevel.Warning)
            self.image.clear_image("No se pudo generar la vista real.")
            self.status.setText("Error: %s" % exc)
        finally:
            QApplication.restoreOverrideCursor()

    # -- tamaño ---------------------------------------------------------------
    def _fit_to_screen(self):
        """Tamaño inicial razonable; si la pantalla es pequeña, el scroll hace el resto."""
        width, height = 1100, 760
        try:
            geo = (self.parent().screen() if self.parent() is not None else self.screen()).availableGeometry()
            width = min(width, int(geo.width() * 0.92))
            height = min(height, int(geo.height() * 0.88))
        except Exception:  # noqa: BLE001
            pass
        self.setMinimumSize(640, 380)
        self.resize(width, height)

    # -- ayudas -------------------------------------------------------------
    @staticmethod
    def _select(combo, data):
        idx = combo.findData(data)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _combo(self, items, current):
        combo = QComboBox()
        for key, label in items:
            combo.addItem(label, key)
        self._select(combo, current)
        return combo

    def _update_preview(self, *_):
        enabled = {k: c.isChecked() for k, c in self.chk.items()}
        self.preview.set_state(self.page.currentData(), self.orient.currentData(),
                               self.template.currentData(), self.style.currentData(),
                               self._aspect, enabled, bool(self.logo.text().strip()))

    def _on_template_changed(self, *_):
        self.preview.clear_for_template_change()   # cambiar de plantilla descarta las posiciones editadas
        self._on_option_changed()

    def _sync_auto(self, *_):
        self.preview.auto_adjust = self.auto_adjust.isChecked()
        self.b_reset.setEnabled(self.preview.has_overrides())

    def _save_template(self):
        label, ok = QInputDialog.getText(self, "Guardar plantilla", "Nombre de la plantilla:")
        if not ok or not label.strip():
            return
        try:
            fractions, spec = self.preview.template_dict_fractions()
            base = QgsApplication.qgisSettingsDirPath()
            path = user_config.save_template(base, label.strip(), fractions, overlay=spec.overlay,
                                             map_frame=spec.map_frame, grid_inside=spec.grid_inside,
                                             title_band=spec.title_band)
            user_config.load_all(base)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Easy Cartography", "No se pudo guardar la plantilla:\n%s" % exc)
            return
        current = self.template.currentData()
        self.template.blockSignals(True)
        self.template.clear()
        for key, text in TEMPLATES.items():
            self.template.addItem(text, key)
        self._select(self.template, current)
        self.template.blockSignals(False)
        QMessageBox.information(self, "Easy Cartography",
                                "Plantilla guardada en:\n%s\n\nYa aparece en la lista de plantillas." % path)

    def _sync_scale(self):
        fixed = self.scale_mode.currentData() == "fixed"
        self.scale_value.setEnabled(fixed)
        self.round.setEnabled(not fixed)

    def _pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Logo", self.logo.text(),
                                              "Imágenes (*.png *.jpg *.jpeg *.svg)")
        if path:
            self.logo.setText(path)
            self._on_option_changed()

    def _pick_dir(self):
        path = QFileDialog.getExistingDirectory(self, "Carpeta de exportación", self.export_dir.text())
        if path:
            self.export_dir.setText(path)

    def _open_config(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._config_folder))

    def accept(self):
        self._save()
        super().accept()

    def _save(self):
        s = QgsSettings()
        for key, value in (
            ("title", self.title.text()), ("author", self.author.text()), ("source", self.source.text()),
            ("logo", self.logo.text()), ("page", self.page.currentData()), ("orient", self.orient.currentData()),
            ("template", self.template.currentData()), ("style", self.style.currentData()),
            ("crs", self.crs.currentData()), ("scale", self.scale_value.value()), ("round", self.round.isChecked()),
            ("legend_mode", self.legend_mode.currentData()), ("export_fmt", self.export_fmt.currentData()),
            ("export_dpi", self.export_dpi.value()), ("export_dir", self.export_dir.text()),
            ("auto_adjust", self.auto_adjust.isChecked()), ("auto_refresh", self.chk_auto_refresh.isChecked()),
        ):
            s.setValue(_S + key, value)
        for key, c in self.chk.items():
            s.setValue(_S + "show_" + key, c.isChecked())

    def options(self):
        return LayoutOptions(
            title=self.title.text(),
            subtitle=self.subtitle.text(),
            author=self.author.text(),
            source=self.source.text(),
            logo_path=self.logo.text().strip(),
            page_size=self.page.currentData(),
            orientation=self.orient.currentData(),
            template=self.template.currentData(),
            style=self.style.currentData(),
            crs_authid=self.crs.currentData() or "",
            fixed_scale=self.scale_value.value() if self.scale_mode.currentData() == "fixed" else None,
            round_scale=self.round.isChecked(),
            show_grid=self.chk["grid"].isChecked(),
            show_overview=self.chk["overview"].isChecked(),
            show_legend=self.chk["legend"].isChecked(),
            show_scalebar=self.chk["scalebar"].isChecked(),
            show_north=self.chk["north"].isChecked(),
            show_info=self.chk["info"].isChecked(),
            legend_mode=self.legend_mode.currentData(),
            export_format=self.export_fmt.currentData(),
            export_dpi=self.export_dpi.value(),
            export_dir=self.export_dir.text().strip(),
            map_layer_ids=list(self._map_ids),
            legend_layer_ids=list(self._legend_ids),
            custom_layout=self.preview.overrides or None,
            auto_adjust=self.auto_adjust.isChecked(),
        )
