# -*- coding: utf-8 -*-
"""Okno Style Exporter: lista warstw + formaty stylów/danych + opcje eksportu."""
import os
import time

from qgis.PyQt.QtCore import QByteArray, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon, QPixmap, QTextCursor
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)
from qgis.core import Qgis, QgsCoordinateReferenceSystem, QgsProject, QgsSettings
from qgis.gui import QgsFileWidget, QgsProjectionSelectionWidget

from . import exporter as ex
from .i18n import tr
from .layers import COL_GROUP, COL_NAME, COL_ORDER, COL_SOURCE, COL_TYPE, LAYER_ID_ROLE, LayerListModel, LayerSortProxy

PLUGIN_DIR = os.path.dirname(__file__)
SETTINGS = "StyleExporter/"

LIGHT = {
    "@bg_color": "#f8f9fb", "@card_bg": "#ffffff", "@text_color": "#1f1f1f", "@muted_text": "#667085",
    "@button_bg": "#ffffff", "@button_hover_bg": "#f1f3f6", "@button_pressed_bg": "#e8eaed",
    "@border_color": "#d0d5dd", "@input_bg": "#ffffff", "@input_disabled_bg": "#f0f0f0",
    "@selection_bg": "#e1f0ff", "@selection_text": "#0052a5", "@header_bg": "#f3f5f8",
    "@alt_row_bg": "#fafbfc", "@scrollbar_handle": "#cdcdcd", "@accent": "#0052a5", "@link_color": "#1f5fbf",
}
DARK = {
    "@bg_color": "#1e1f22", "@card_bg": "#25272b", "@text_color": "#e8eaed", "@muted_text": "#9aa0a6",
    "@button_bg": "#1e1f22", "@button_hover_bg": "#34363b", "@button_pressed_bg": "#3b3e44",
    "@border_color": "#44474f", "@input_bg": "#2b2d31", "@input_disabled_bg": "#3c3f41",
    "@selection_bg": "#0052a5", "@selection_text": "#ffffff", "@header_bg": "#2b2d31",
    "@alt_row_bg": "#2f3136", "@scrollbar_handle": "#4e5254", "@accent": "#7fb3ff", "@link_color": "#7fb3ff",
}

ENCODINGS = ["UTF-8", "windows-1250", "ISO-8859-2", "windows-1252", "ISO-8859-1", "System"]


def _settings_bool(settings, key, default):
    return settings.value(SETTINGS + key, default, type=bool)


class StyleExporterDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent or iface.mainWindow())
        self.iface = iface
        self.project = QgsProject.instance()
        self._exporter = None
        self._last_folder = ""

        self.setObjectName("styleExporterDialog")
        self.setWindowTitle(tr("Style Exporter"))
        self.setWindowIcon(QIcon(os.path.join(PLUGIN_DIR, "icon.png")))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint
                            | Qt.WindowType.WindowMinimizeButtonHint)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(720, 480)
        self.resize(1100, 720)

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(250)
        self._refresh_timer.timeout.connect(self.reload_layers)

        self._build_ui()
        self.apply_modern_style()
        self._load_settings()
        self._connect_project()
        self.reload_layers()

    # ================================================================== UI

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # --- nagłówek
        header = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(QPixmap(os.path.join(PLUGIN_DIR, "icon.png")).scaled(
            32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        header.addWidget(icon)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(tr("Style Exporter"))
        title.setObjectName("titleLabel")
        subtitle = QLabel(tr("Export layer styles and data"))
        subtitle.setObjectName("subtitleLabel")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        root.addLayout(header)

        # --- główny podział: warstwy | opcje, pod spodem dziennik
        self.vsplit = QSplitter(Qt.Orientation.Vertical)
        self.hsplit = QSplitter(Qt.Orientation.Horizontal)
        self.hsplit.addWidget(self._build_layers_panel())
        self.hsplit.addWidget(self._build_options_panel())
        self.hsplit.setStretchFactor(0, 3)
        self.hsplit.setStretchFactor(1, 2)
        self.hsplit.setChildrenCollapsible(False)
        self.hsplit.setSizes([620, 480])
        self.vsplit.addWidget(self.hsplit)
        self.vsplit.addWidget(self._build_log_panel())
        self.vsplit.setStretchFactor(0, 5)
        self.vsplit.setStretchFactor(1, 1)
        self.vsplit.setSizes([600, 110])
        root.addWidget(self.vsplit, 1)

        # --- dół: postęp + przyciski
        bottom = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        self.progress.setFormat("")
        self.progress.setValue(0)
        self.progress.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        bottom.addWidget(self.progress, 1)
        self.openFolderButton = QToolButton()
        self.openFolderButton.setObjectName("linkButton")
        self.openFolderButton.setText(tr("Open folder"))
        self.openFolderButton.setEnabled(False)
        self.openFolderButton.clicked.connect(self._open_last_folder)
        bottom.addWidget(self.openFolderButton)
        self.cancelButton = QPushButton(tr("Cancel"))
        self.cancelButton.setObjectName("cancelButton")
        self.cancelButton.setEnabled(False)
        self.cancelButton.clicked.connect(self._cancel_export)
        bottom.addWidget(self.cancelButton)
        self.exportButton = QPushButton(tr("Export"))
        self.exportButton.setObjectName("exportButton")
        self.exportButton.setDefault(True)
        self.exportButton.clicked.connect(self.run_export)
        bottom.addWidget(self.exportButton)
        self.closeButton = QPushButton(tr("Close"))
        self.closeButton.clicked.connect(self.reject)
        bottom.addWidget(self.closeButton)
        root.addLayout(bottom)

    def _build_layers_panel(self):
        box = QGroupBox(tr("Layers"))
        lay = QVBoxLayout(box)
        lay.setSpacing(6)

        top = QHBoxLayout()
        self.filterEdit = QLineEdit()
        self.filterEdit.setPlaceholderText(tr("Filter layers…"))
        self.filterEdit.setClearButtonEnabled(True)
        top.addWidget(self.filterEdit, 1)
        self.ignoreCaseCheck = QCheckBox(tr("Ignore case"))
        self.ignoreCaseCheck.setToolTip(tr("Sort A→Z / a→z together, e.g. A1, a2, B1, b2"))
        top.addWidget(self.ignoreCaseCheck)
        lay.addLayout(top)

        self.model = LayerListModel(self)
        self.proxy = LayerSortProxy(self)
        self.proxy.setSourceModel(self.model)
        self.view = QTreeView()
        self.view.setObjectName("layerView")
        self.view.setModel(self.proxy)
        self.view.setRootIsDecorated(False)
        self.view.setUniformRowHeights(True)  # szybkie przewijanie przy 900+ warstwach
        self.view.setAlternatingRowColors(True)
        self.view.setSortingEnabled(True)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        hdr = self.view.header()
        hdr.setStretchLastSection(True)
        hdr.setSectionResizeMode(COL_ORDER, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(COL_TYPE, QHeaderView.ResizeMode.ResizeToContents)
        hdr.resizeSection(COL_NAME, 260)
        hdr.resizeSection(COL_SOURCE, 160)
        self.view.sortByColumn(COL_ORDER, Qt.SortOrder.AscendingOrder)
        lay.addWidget(self.view, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        self.checkAllButton = QPushButton(tr("Check all"))
        self.uncheckAllButton = QPushButton(tr("Uncheck all"))
        self.invertButton = QPushButton(tr("Invert"))
        self.fromPanelButton = QPushButton(tr("From Layers panel"))
        self.fromPanelButton.setToolTip(tr("Check the layers selected in the QGIS Layers panel"))
        self.refreshButton = QToolButton()
        self.refreshButton.setText("⟳")
        self.refreshButton.setToolTip(tr("Refresh"))
        for b in (self.checkAllButton, self.uncheckAllButton, self.invertButton):
            b.setToolTip(tr("Buttons work on the layers visible after filtering"))
        for b in (self.checkAllButton, self.uncheckAllButton, self.invertButton, self.fromPanelButton):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self.refreshButton)
        lay.addLayout(buttons)

        self.countLabel = QLabel()
        self.countLabel.setObjectName("countLabel")
        lay.addWidget(self.countLabel)

        self.filterEdit.textChanged.connect(self._on_filter)
        self.ignoreCaseCheck.toggled.connect(self.proxy.set_ignore_case)
        self.model.itemChanged.connect(self._on_item_changed)
        self.view.selectionModel().currentChanged.connect(lambda *_: self._update_preview())
        self.view.doubleClicked.connect(self._toggle_index)
        self.checkAllButton.clicked.connect(lambda: self._set_visible_checked(True))
        self.uncheckAllButton.clicked.connect(lambda: self._set_visible_checked(False))
        self.invertButton.clicked.connect(lambda: self._set_visible_checked(None))
        self.fromPanelButton.clicked.connect(self._check_from_layer_panel)
        self.refreshButton.clicked.connect(self.reload_layers)
        return box

    def _build_options_panel(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(400)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(4)
        self.format_checks = {}

        # --- style
        styles = QGroupBox(tr("Styles"))
        row = QHBoxLayout(styles)
        for fmt in ex.STYLE_FORMATS:
            row.addWidget(self._format_check(fmt))
        row.addStretch(1)
        lay.addWidget(styles)

        # --- dane
        data = QGroupBox(tr("Data"))
        grid = QGridLayout(data)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        grid.addWidget(self._small_label(tr("Vector")), 0, 0, 1, 3)
        cols = 3
        vectors = ex.available_vector_formats()
        for i, fmt in enumerate(vectors):
            grid.addWidget(self._format_check(fmt), 1 + i // cols, i % cols)
        r = 2 + (len(vectors) - 1) // cols
        grid.addWidget(self._small_label(tr("Raster")), r, 0, 1, 3)
        for i, fmt in enumerate(ex.RASTER_FORMATS):
            grid.addWidget(self._format_check(fmt), r + 1, i)
        hint = self._small_label(tr("Vector formats are skipped for raster layers and vice versa."))
        hint.setWordWrap(True)
        grid.addWidget(hint, r + 2, 0, 1, 3)
        lay.addWidget(data)

        # --- opcje
        opts = QGroupBox(tr("Options"))
        form = QVBoxLayout(opts)
        form.setSpacing(5)
        self.styleWithDataCheck = QCheckBox(tr("Save style with data"))
        self.styleWithDataCheck.setToolTip(tr("QML next to files, inside GeoPackage/SpatiaLite") + " - "
                                           + tr("QGIS loads such a style automatically when the file is opened"))
        form.addWidget(self.styleWithDataCheck)

        gpkg_row = QHBoxLayout()
        self.gpkgSingleCheck = QCheckBox(tr("All layers into one GeoPackage"))
        self.gpkgNameEdit = QLineEdit()
        self.gpkgNameEdit.setPlaceholderText(tr("File name"))
        self.gpkgNameEdit.setMinimumWidth(110)
        self.gpkgNameEdit.setMaximumWidth(200)
        gpkg_row.addWidget(self.gpkgSingleCheck)
        gpkg_row.addWidget(self.gpkgNameEdit)
        gpkg_row.addWidget(QLabel(".gpkg"))
        gpkg_row.addStretch(1)
        form.addLayout(gpkg_row)

        self.onlySelectedCheck = QCheckBox(tr("Only selected features"))
        self.onlySelectedCheck.setToolTip(tr("Layers without selection are exported completely"))
        form.addWidget(self.onlySelectedCheck)

        crs_row = QHBoxLayout()
        self.reprojectCheck = QCheckBox(tr("Reproject to"))
        self.reprojectCheck.setToolTip(tr("Rasters are saved in their own CRS"))
        self.crsWidget = QgsProjectionSelectionWidget()
        self.crsWidget.setCrs(self.project.crs())
        crs_row.addWidget(self.reprojectCheck)
        crs_row.addWidget(self.crsWidget, 1)
        form.addLayout(crs_row)

        enc_row = QHBoxLayout()
        enc_row.addWidget(QLabel(tr("Encoding")))
        self.encodingCombo = QComboBox()
        self.encodingCombo.setEditable(True)
        self.encodingCombo.addItems(ENCODINGS)
        enc_row.addWidget(self.encodingCombo)
        enc_row.addStretch(1)
        form.addLayout(enc_row)

        self.subfoldersCheck = QCheckBox(tr("Subfolder for each format"))
        form.addWidget(self.subfoldersCheck)
        self.overwriteCheck = QCheckBox(tr("Overwrite existing files"))
        form.addWidget(self.overwriteCheck)
        lay.addWidget(opts)

        # --- nazwy plików
        names = QGroupBox(tr("File names"))
        nlay = QVBoxLayout(names)
        nlay.setSpacing(5)
        self.nameLayerRadio = QRadioButton(tr("Layer name"))
        self.nameSourceRadio = QRadioButton(tr("Source file name"))
        self.nameSourceRadio.setToolTip(tr(
            "Use the original file name (e.g. roads.shp → roads.qml), so styles match the data files "
            "when reused in another project. Layers without a file use the layer name."))
        self.nameGroup = QButtonGroup(self)
        self.nameGroup.addButton(self.nameLayerRadio)
        self.nameGroup.addButton(self.nameSourceRadio)
        radios = QHBoxLayout()
        radios.addWidget(self.nameLayerRadio)
        radios.addWidget(self.nameSourceRadio)
        radios.addStretch(1)
        nlay.addLayout(radios)
        ps = QFormLayout()
        ps.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.prefixEdit = QLineEdit()
        self.suffixEdit = QLineEdit()
        ps.addRow(tr("Prefix"), self.prefixEdit)
        ps.addRow(tr("Suffix"), self.suffixEdit)
        nlay.addLayout(ps)
        self.previewLabel = QLabel()
        self.previewLabel.setObjectName("previewLabel")
        self.previewLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.previewLabel.setWordWrap(True)
        nlay.addWidget(self.previewLabel)
        lay.addWidget(names)

        # --- folder
        out = QGroupBox(tr("Output folder"))
        olay = QVBoxLayout(out)
        self.folderWidget = QgsFileWidget()
        self.folderWidget.setStorageMode(QgsFileWidget.StorageMode.GetDirectory)
        self.folderWidget.setDialogTitle(tr("Choose output folder"))
        olay.addWidget(self.folderWidget)
        lay.addWidget(out)
        lay.addStretch(1)

        scroll.setWidget(content)

        for w in (self.prefixEdit, self.suffixEdit):
            w.textChanged.connect(self._update_preview)
        self.nameGroup.buttonToggled.connect(lambda *_: self._update_preview())
        self.gpkgSingleCheck.toggled.connect(self._update_enabled)
        self.reprojectCheck.toggled.connect(self._update_enabled)
        if "gpkg" in self.format_checks:
            self.format_checks["gpkg"].toggled.connect(self._update_enabled)
        for check in self.format_checks.values():
            check.toggled.connect(self._update_preview)
        return scroll

    def _build_log_panel(self):
        box = QGroupBox(tr("Log"))
        lay = QVBoxLayout(box)
        lay.setContentsMargins(8, 4, 8, 6)
        self.logView = QPlainTextEdit()
        self.logView.setObjectName("logView")
        self.logView.setReadOnly(True)
        self.logView.setMaximumBlockCount(20000)
        lay.addWidget(self.logView)
        return box

    def _format_check(self, fmt):
        check = QCheckBox(fmt.label)
        check.setToolTip(f"*{fmt.ext}")
        self.format_checks[fmt.key] = check
        return check

    @staticmethod
    def _small_label(text):
        label = QLabel(text)
        label.setObjectName("hintLabel")
        return label

    # ================================================================== styl

    def apply_modern_style(self):
        palette = QApplication.palette()
        is_dark = palette.color(palette.ColorRole.Window).lightness() < 128
        theme = dict(DARK if is_dark else LIGHT)
        icons = os.path.join(PLUGIN_DIR, "icons").replace("\\", "/")
        theme["@arrow_icon"] = f"{icons}/chevron_{'light' if is_dark else 'dark'}.svg"
        theme["@check_icon"] = f"{icons}/check.svg"
        path = os.path.join(PLUGIN_DIR, "style.qss")
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            qss = f.read()
        for key in sorted(theme, key=len, reverse=True):  # dłuższe klucze najpierw (@input_bg vs @input_..)
            qss = qss.replace(key, theme[key])
        self.setStyleSheet(qss)

    # ================================================================== ustawienia

    def _load_settings(self):
        s = QgsSettings()
        saved = s.value(SETTINGS + "formats", ["qml"])
        if isinstance(saved, str):
            saved = [saved] if saved else []
        for key, check in self.format_checks.items():
            check.setChecked(key in (saved or []))
        self.ignoreCaseCheck.setChecked(_settings_bool(s, "ignoreCase", True))
        self.proxy.set_ignore_case(self.ignoreCaseCheck.isChecked())
        self.styleWithDataCheck.setChecked(_settings_bool(s, "styleWithData", True))
        self.gpkgSingleCheck.setChecked(_settings_bool(s, "gpkgSingle", False))
        self.gpkgNameEdit.setText(s.value(SETTINGS + "gpkgName", "export"))
        self.onlySelectedCheck.setChecked(_settings_bool(s, "onlySelected", False))
        self.reprojectCheck.setChecked(_settings_bool(s, "reproject", False))
        authid = s.value(SETTINGS + "crs", "")
        if authid:
            self.crsWidget.setCrs(QgsCoordinateReferenceSystem(authid))
        self.encodingCombo.setCurrentText(s.value(SETTINGS + "encoding", "UTF-8"))
        self.subfoldersCheck.setChecked(_settings_bool(s, "subfolders", False))
        self.overwriteCheck.setChecked(_settings_bool(s, "overwrite", True))
        (self.nameSourceRadio if s.value(SETTINGS + "nameMode", ex.NAME_LAYER) == ex.NAME_SOURCE
         else self.nameLayerRadio).setChecked(True)
        self.prefixEdit.setText(s.value(SETTINGS + "prefix", ""))
        self.suffixEdit.setText(s.value(SETTINGS + "suffix", ""))
        self.folderWidget.setFilePath(s.value(SETTINGS + "folder", ""))
        geometry = s.value(SETTINGS + "geometry", None)
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        for key, splitter in (("hsplit", self.hsplit), ("vsplit", self.vsplit)):
            state = s.value(SETTINGS + key, None)
            if isinstance(state, QByteArray):
                splitter.restoreState(state)
        self._update_enabled()

    def _save_settings(self):
        s = QgsSettings()
        s.setValue(SETTINGS + "formats", self.selected_formats())
        s.setValue(SETTINGS + "ignoreCase", self.ignoreCaseCheck.isChecked())
        s.setValue(SETTINGS + "styleWithData", self.styleWithDataCheck.isChecked())
        s.setValue(SETTINGS + "gpkgSingle", self.gpkgSingleCheck.isChecked())
        s.setValue(SETTINGS + "gpkgName", self.gpkgNameEdit.text())
        s.setValue(SETTINGS + "onlySelected", self.onlySelectedCheck.isChecked())
        s.setValue(SETTINGS + "reproject", self.reprojectCheck.isChecked())
        crs = self.crsWidget.crs()
        s.setValue(SETTINGS + "crs", crs.authid() if crs.isValid() else "")
        s.setValue(SETTINGS + "encoding", self.encodingCombo.currentText())
        s.setValue(SETTINGS + "subfolders", self.subfoldersCheck.isChecked())
        s.setValue(SETTINGS + "overwrite", self.overwriteCheck.isChecked())
        s.setValue(SETTINGS + "nameMode", self.name_mode())
        s.setValue(SETTINGS + "prefix", self.prefixEdit.text())
        s.setValue(SETTINGS + "suffix", self.suffixEdit.text())
        s.setValue(SETTINGS + "folder", self.folderWidget.filePath())
        s.setValue(SETTINGS + "geometry", self.saveGeometry())
        s.setValue(SETTINGS + "hsplit", self.hsplit.saveState())
        s.setValue(SETTINGS + "vsplit", self.vsplit.saveState())

    # ================================================================== warstwy

    def _connect_project(self):
        self.project.layersAdded.connect(self._schedule_refresh)
        self.project.layersRemoved.connect(self._schedule_refresh)
        self.project.cleared.connect(self._schedule_refresh)
        self.project.readProject.connect(self._schedule_refresh)
        root = self.project.layerTreeRoot()
        root.nameChanged.connect(self._schedule_refresh)
        root.addedChildren.connect(self._schedule_refresh)
        root.removedChildren.connect(self._schedule_refresh)

    def disconnect_project(self):
        signals = [self.project.layersAdded, self.project.layersRemoved, self.project.cleared,
                   self.project.readProject]
        root = self.project.layerTreeRoot()
        signals += [root.nameChanged, root.addedChildren, root.removedChildren]
        for signal in signals:
            try:
                signal.disconnect(self._schedule_refresh)
            except (TypeError, RuntimeError):  # już rozłączony
                pass

    def _schedule_refresh(self, *args):
        if self._exporter is None and self.isVisible():
            self._refresh_timer.start()

    def reload_layers(self):
        if self._exporter is not None:
            return
        self.view.setUpdatesEnabled(False)
        self.model.blockSignals(True)
        self.model.reload(self.project)
        self.model.blockSignals(False)
        self.proxy.invalidate()
        self.view.setUpdatesEnabled(True)
        self.view.viewport().update()
        self._update_count()
        self._update_preview()

    def _on_filter(self, text):
        self.proxy.set_filter_text(text)
        self._update_count()

    def _on_item_changed(self, item):
        if item.column() == COL_NAME:
            self._update_count()

    def _toggle_index(self, proxy_index):
        item = self.model.name_item(self.proxy.mapToSource(proxy_index).row())
        item.setCheckState(Qt.CheckState.Unchecked if item.checkState() == Qt.CheckState.Checked
                           else Qt.CheckState.Checked)

    def keyPressEvent(self, event):
        # Spacja przełącza zaznaczenie wszystkich podświetlonych wierszy
        if event.key() == Qt.Key.Key_Space and self.view.hasFocus():
            rows = self.view.selectionModel().selectedRows(COL_NAME)
            if rows:
                items = [self.model.name_item(self.proxy.mapToSource(i).row()) for i in rows]
                target = Qt.CheckState.Unchecked if all(
                    i.checkState() == Qt.CheckState.Checked for i in items) else Qt.CheckState.Checked
                self._bulk_set(items, target)
                return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.filterEdit.hasFocus():
            return  # Enter w filtrze nie uruchamia eksportu
        super().keyPressEvent(event)

    def _visible_items(self):
        return [self.model.name_item(self.proxy.mapToSource(self.proxy.index(r, 0)).row())
                for r in range(self.proxy.rowCount())]

    def _bulk_set(self, items, state_or_none):
        self.model.blockSignals(True)
        for item in items:
            if state_or_none is None:
                state = (Qt.CheckState.Unchecked if item.checkState() == Qt.CheckState.Checked
                         else Qt.CheckState.Checked)
            else:
                state = state_or_none
            item.setCheckState(state)
        self.model.blockSignals(False)
        self.view.viewport().update()
        self._update_count()

    def _set_visible_checked(self, value):
        state = None if value is None else (Qt.CheckState.Checked if value else Qt.CheckState.Unchecked)
        self._bulk_set(self._visible_items(), state)

    def _check_from_layer_panel(self):
        ids = {layer.id() for layer in self.iface.layerTreeView().selectedLayersRecursive()}
        items = [self.model.name_item(r) for r in range(self.model.rowCount())]
        self.model.blockSignals(True)
        for item in items:
            item.setCheckState(Qt.CheckState.Checked if item.data(LAYER_ID_ROLE) in ids
                               else Qt.CheckState.Unchecked)
        self.model.blockSignals(False)
        self.view.viewport().update()
        self._update_count()

    def _update_count(self):
        checked = len(self.model.checked_ids())
        total = self.model.rowCount()
        text = tr("{0} of {1} layers checked").format(checked, total)
        if self.proxy.rowCount() != total:
            text += f"  ·  {self.proxy.rowCount()} / {total}"
        self.countLabel.setText(text)
        self._update_preview()

    def checked_layers(self):
        layers = []
        for r in range(self.proxy.rowCount()):  # kolejność jak na liście (z sortowaniem)
            item = self.model.name_item(self.proxy.mapToSource(self.proxy.index(r, 0)).row())
            if item.checkState() == Qt.CheckState.Checked:
                layer = self.project.mapLayer(item.data(LAYER_ID_ROLE))
                if layer is not None:
                    layers.append(layer)
        # warstwy zaznaczone, ale ukryte filtrem, też eksportujemy
        listed = {lyr.id() for lyr in layers}
        for layer_id in self.model.checked_ids():
            if layer_id not in listed:
                layer = self.project.mapLayer(layer_id)
                if layer is not None:
                    layers.append(layer)
        return layers

    # ================================================================== opcje

    def selected_formats(self):
        return [key for key, check in self.format_checks.items() if check.isChecked()]

    def name_mode(self):
        return ex.NAME_SOURCE if self.nameSourceRadio.isChecked() else ex.NAME_LAYER

    def _update_enabled(self, *args):
        gpkg = "gpkg" in self.format_checks and self.format_checks["gpkg"].isChecked()
        self.gpkgSingleCheck.setEnabled(gpkg)
        self.gpkgNameEdit.setEnabled(gpkg and self.gpkgSingleCheck.isChecked())
        self.crsWidget.setEnabled(self.reprojectCheck.isChecked())

    def _update_preview(self, *args):
        index = self.view.currentIndex()
        layer = None
        if index.isValid():
            item = self.model.name_item(self.proxy.mapToSource(index).row())
            layer = self.project.mapLayer(item.data(LAYER_ID_ROLE))
        if layer is None:
            ids = self.model.checked_ids() or ([self.model.name_item(0).data(LAYER_ID_ROLE)]
                                               if self.model.rowCount() else [])
            layer = self.project.mapLayer(ids[0]) if ids else None
        if layer is None:
            self.previewLabel.setText("")
            return
        name = ex.base_name(layer, self.name_mode(), self.prefixEdit.text(), self.suffixEdit.text())
        exts = [ex.ALL_FORMATS[k].ext for k in self.selected_formats()] or [".qml"]
        self.previewLabel.setText(tr("Example: {0}").format(", ".join(name + e for e in exts[:4])
                                                             + (" …" if len(exts) > 4 else "")))

    def build_options(self):
        crs = self.crsWidget.crs() if self.reprojectCheck.isChecked() else None
        encoding = self.encodingCombo.currentText().strip() or "UTF-8"
        return ex.ExportOptions(
            folder=self.folderWidget.filePath().strip(),
            formats=self.selected_formats(),
            name_mode=self.name_mode(),
            prefix=self.prefixEdit.text(),
            suffix=self.suffixEdit.text(),
            crs=crs if crs is not None and crs.isValid() else None,
            only_selected=self.onlySelectedCheck.isChecked(),
            encoding=encoding,
            subfolders=self.subfoldersCheck.isChecked(),
            style_with_data=self.styleWithDataCheck.isChecked(),
            gpkg_single_file=self.gpkgSingleCheck.isChecked() and self.gpkgSingleCheck.isEnabled(),
            gpkg_file_name=self.gpkgNameEdit.text().strip() or "export",
            overwrite=self.overwriteCheck.isChecked(),
        )

    # ================================================================== eksport

    def _log(self, level, text):
        colors = {"ok": "#2e9e5b", "info": "#5a8dd6", "warning": "#d08a00", "error": "#d64541"}
        marks = {"ok": "✔", "info": "ℹ", "warning": "⚠", "error": "✖"}
        stamp = time.strftime("%H:%M:%S")
        safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.logView.appendHtml(f'<span style="color:#888">{stamp}</span> '
                                f'<span style="color:{colors.get(level, "#888")}">{marks.get(level, "")}</span> {safe}')
        self.logView.moveCursor(QTextCursor.MoveOperation.End)

    def _progress(self, i, n, text):
        self.progress.setMaximum(max(n, 1))
        self.progress.setValue(i)
        self.progress.setFormat(tr("Exporting {0}/{1}: {2}").format(min(i + 1, n), n, text) if text else "%p%")
        QApplication.processEvents()

    def _set_running(self, running):
        for w in (self.hsplit, self.exportButton, self.closeButton):
            w.setEnabled(not running)
        self.cancelButton.setEnabled(running)

    def _warn(self, text):
        self.iface.messageBar().pushWarning(tr("Style Exporter"), text)
        self._log("warning", text)

    def run_export(self):
        options = self.build_options()
        layers = self.checked_layers()
        if not layers:
            return self._warn(tr("Check at least one layer."))
        if not options.formats:
            return self._warn(tr("Choose at least one style or data format."))
        if not options.folder:
            return self._warn(tr("Choose the output folder."))
        self._save_settings()

        self._exporter = ex.LayerExporter(options, self.project, tr=tr, progress=self._progress, log=self._log)
        self._set_running(True)
        self.openFolderButton.setEnabled(False)
        try:
            result = self._exporter.run(layers)
        finally:
            self._exporter = None
            self._set_running(False)

        self._last_folder = options.folder
        self.openFolderButton.setEnabled(os.path.isdir(options.folder))
        summary = tr("Done: {0} files, {1} errors, {2} skipped.").format(
            len(result.written), len(result.errors), len(result.skipped))
        if result.canceled:
            summary = tr("Export canceled.") + " " + summary
        self._log("error" if result.errors else "info", summary)
        self.progress.setFormat(summary)
        self._notify(result, options.folder)

    def _notify(self, result, folder):
        bar = self.iface.messageBar()
        if result.errors:
            bar.pushWarning(tr("Style Exporter"), tr("Export finished with errors - see the plugin log.")
                            + f" ({len(result.errors)})")
            return
        widget = bar.createMessage(tr("Style Exporter"), tr("Saved {0} files in {1}").format(len(result.written), folder))
        button = QPushButton(tr("Open folder"), widget)
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)))
        widget.layout().addWidget(button)
        bar.pushWidget(widget, Qgis.MessageLevel.Success, 10)

    def _cancel_export(self):
        if self._exporter is not None:
            self._exporter.cancel()

    def _open_last_folder(self):
        if self._last_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._last_folder))

    # ================================================================== zdarzenia

    def showEvent(self, event):
        super().showEvent(event)
        self.reload_layers()

    def closeEvent(self, event):
        if self._exporter is not None:  # najpierw przerwij eksport
            self._exporter.cancel()
            event.ignore()
            return
        super().closeEvent(event)  # QDialog wywoła reject()

    def reject(self):  # Esc / zamknięcie okna
        if self._exporter is not None:
            self._exporter.cancel()
            return
        self._save_settings()
        super().reject()
