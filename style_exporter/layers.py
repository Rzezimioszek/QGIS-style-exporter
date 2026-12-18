# -*- coding: utf-8 -*-
"""Model listy warstw projektu: zaznaczanie checkboxami, filtr tekstowy, sortowanie naturalne."""
import re

from qgis.PyQt.QtCore import QSortFilterProxyModel, Qt
from qgis.PyQt.QtGui import QStandardItem, QStandardItemModel
from qgis.core import Qgis, QgsIconUtils, QgsLayerTree, QgsProject

from .exporter import source_name
from .i18n import tr

LAYER_ID_ROLE = Qt.ItemDataRole.UserRole + 1
ORDER_ROLE = Qt.ItemDataRole.UserRole + 2

COL_ORDER, COL_NAME, COL_TYPE, COL_SOURCE, COL_GROUP = range(5)

_TYPE_NAMES = {
    Qgis.LayerType.Vector: "vector",
    Qgis.LayerType.Raster: "raster",
    Qgis.LayerType.Mesh: "mesh",
    Qgis.LayerType.VectorTile: "vector tiles",
    Qgis.LayerType.PointCloud: "point cloud",
}

_DIGITS = re.compile(r"(\d+)")


def natural_key(text, ignore_case):
    """'warstwa10' po 'warstwa9'. Przy rozróżnianiu wielkości liter remisy rozstrzyga kolejność kodów."""
    text = text or ""
    key_text = text.casefold() if ignore_case else text
    parts = _DIGITS.split(key_text)
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts if p != ""], text


def project_layers(project=None):
    """[(warstwa, ścieżka grupy)] w kolejności drzewa warstw; warstwy spoza drzewa na końcu."""
    project = project or QgsProject.instance()
    result, seen = [], set()

    def walk(group, path):
        for child in group.children():
            if QgsLayerTree.isGroup(child):
                walk(child, path + [child.name()])
            elif QgsLayerTree.isLayer(child):
                layer = child.layer()
                if layer is not None and layer.id() not in seen:
                    seen.add(layer.id())
                    result.append((layer, " / ".join(path)))

    walk(project.layerTreeRoot(), [])
    for layer in project.mapLayers().values():
        if layer.id() not in seen:
            result.append((layer, ""))
    return result


class LayerSortProxy(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ignore_case = True
        self._text = ""
        self.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def set_ignore_case(self, value):
        self.ignore_case = bool(value)
        self.invalidate()
        self.sort(self.sortColumn(), self.sortOrder())

    def set_filter_text(self, text):
        self._text = (text or "").casefold().strip()
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        if not self._text:
            return True
        model = self.sourceModel()
        haystack = " ".join(
            str(model.index(row, col, parent).data() or "") for col in (COL_NAME, COL_SOURCE, COL_GROUP, COL_TYPE)
        ).casefold()
        return all(word in haystack for word in self._text.split())

    def lessThan(self, left, right):
        if left.column() == COL_ORDER:
            return (left.data(ORDER_ROLE) or 0) < (right.data(ORDER_ROLE) or 0)
        return natural_key(left.data(), self.ignore_case) < natural_key(right.data(), self.ignore_case)


class LayerListModel(QStandardItemModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHorizontalHeaderLabels(["#", tr("Name"), tr("Type"), tr("Source file"), tr("Group")])

    def reload(self, project=None):
        """Wczytuje warstwy projektu, zachowując zaznaczenia po id warstwy."""
        checked = set(self.checked_ids())
        first_load = self.rowCount() == 0
        self.removeRows(0, self.rowCount())
        for order, (layer, group) in enumerate(project_layers(project), start=1):
            num = QStandardItem()
            num.setData(order, Qt.ItemDataRole.DisplayRole)
            num.setData(order, ORDER_ROLE)
            num.setEditable(False)

            name = QStandardItem(QgsIconUtils.iconForLayer(layer), layer.name())
            name.setData(layer.id(), LAYER_ID_ROLE)
            name.setEditable(False)
            name.setCheckable(True)
            name.setCheckState(Qt.CheckState.Checked if layer.id() in checked else Qt.CheckState.Unchecked)
            name.setToolTip(layer.source())

            kind = QStandardItem(tr(_TYPE_NAMES.get(layer.type(), "other")))
            kind.setEditable(False)
            src = QStandardItem(source_name(layer) or "")
            src.setEditable(False)
            grp = QStandardItem(group)
            grp.setEditable(False)
            self.appendRow([num, name, kind, src, grp])
        return first_load

    def name_item(self, row):
        return self.item(row, COL_NAME)

    def checked_ids(self):
        return [self.name_item(r).data(LAYER_ID_ROLE) for r in range(self.rowCount())
                if self.name_item(r).checkState() == Qt.CheckState.Checked]
