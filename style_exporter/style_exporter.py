# -*- coding: utf-8 -*-
"""
Style Exporter - wtyczka QGIS 3.34+ / QGIS 4 (Qt5 i Qt6).

Masowy eksport stylów (QML, SLD) i danych (GPKG, SHP, GeoJSON, ... , GeoTIFF) wybranych warstw.

    copyright            : (C) 2024-2026 by Łukasz Świątek
    email                : lukasz.swiatek1996@gmail.com

This program is free software; you can redistribute it and/or modify it under the terms of the
GNU General Public License as published by the Free Software Foundation; either version 2 of the
License, or (at your option) any later version.
"""
import os

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .i18n import tr

PLUGIN_DIR = os.path.dirname(__file__)


class StyleExporter:
    """Implementacja wtyczki QGIS."""

    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dlg = None
        self.menu = tr("&Style Exporter")

    def initGui(self):
        self.action = QAction(QIcon(os.path.join(PLUGIN_DIR, "icon32.png")),
                              tr("Export layer styles and data"), self.iface.mainWindow())
        self.action.setObjectName("styleExporterAction")
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu(self.menu, self.action)

    def unload(self):
        if self.action is not None:
            self.iface.removePluginMenu(self.menu, self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.deleteLater()
            self.action = None
        if self.dlg is not None:
            self.dlg.disconnect_project()
            self.dlg.close()
            self.dlg.deleteLater()
            self.dlg = None

    def run(self):
        if self.dlg is None:
            from .dialog import StyleExporterDialog
            self.dlg = StyleExporterDialog(self.iface)
        self.dlg.show()
        self.dlg.raise_()
        self.dlg.activateWindow()
