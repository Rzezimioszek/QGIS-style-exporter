# -*- coding: utf-8 -*-
"""Style Exporter - inicjalizacja wtyczki QGIS. (C) 2024-2026 Łukasz Świątek, GPL-2.0-or-later."""


def classFactory(iface):  # pylint: disable=invalid-name
    from .style_exporter import StyleExporter
    return StyleExporter(iface)
