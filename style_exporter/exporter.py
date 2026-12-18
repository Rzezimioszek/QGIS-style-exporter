# -*- coding: utf-8 -*-
"""
Rdzeń eksportu Style Exporter - bez GUI, działa w wątku głównym QGIS.

Eksportuje dla każdej wybranej warstwy:
  * style: QML, SLD,
  * dane wektorowe: dowolny sterownik OGR z listy VECTOR_FORMATS (GPKG, SHP, GeoJSON, ...),
  * dane rastrowe: GeoTIFF.

Wszystkie pliki danej warstwy mają tę samą nazwę bazową (prefiks + nazwa + sufiks), dzięki czemu
QGIS automatycznie wczyta styl `nazwa.qml` leżący obok `nazwa.shp`.
"""
import os
import re
from dataclasses import dataclass, field

from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeedback,
    QgsProject,
    QgsProviderRegistry,
    QgsRasterFileWriter,
    QgsRasterPipe,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

# Qgis.RasterFileWriterResult (QGIS 3.32+) albo stary enum QgsRasterFileWriter.WriterError
_RASTER_SUCCESS = (Qgis.RasterFileWriterResult.Success if hasattr(Qgis, "RasterFileWriterResult")
                   else QgsRasterFileWriter.NoError)

# ------------------------------------------------------------------ formaty


@dataclass(frozen=True)
class ExportFormat:
    key: str          # identyfikator (zapisywany w ustawieniach)
    label: str        # nazwa w interfejsie
    ext: str          # rozszerzenie z kropką
    kind: str         # 'style' | 'vector' | 'raster'
    driver: str = ""  # sterownik OGR/GDAL
    sidecar: bool = True  # czy obok pliku danych ma sens plik .qml (QGIS wczyta go jako domyślny styl)


STYLE_FORMATS = [
    ExportFormat("qml", "QML (QGIS)", ".qml", "style"),
    ExportFormat("sld", "SLD (OGC)", ".sld", "style"),
]

VECTOR_FORMATS = [
    ExportFormat("gpkg", "GeoPackage", ".gpkg", "vector", "GPKG", sidecar=False),
    ExportFormat("shp", "ESRI Shapefile", ".shp", "vector", "ESRI Shapefile"),
    ExportFormat("geojson", "GeoJSON", ".geojson", "vector", "GeoJSON"),
    ExportFormat("fgb", "FlatGeobuf", ".fgb", "vector", "FlatGeobuf"),
    ExportFormat("gml", "GML", ".gml", "vector", "GML"),
    ExportFormat("kml", "KML", ".kml", "vector", "KML", sidecar=False),
    ExportFormat("dxf", "AutoCAD DXF", ".dxf", "vector", "DXF", sidecar=False),
    ExportFormat("tab", "MapInfo TAB", ".tab", "vector", "MapInfo File"),
    ExportFormat("csv", "CSV", ".csv", "vector", "CSV"),
    ExportFormat("xlsx", "MS Excel (XLSX)", ".xlsx", "vector", "XLSX", sidecar=False),
    ExportFormat("sqlite", "SpatiaLite", ".sqlite", "vector", "SpatiaLite"),
]

RASTER_FORMATS = [
    ExportFormat("tif", "GeoTIFF", ".tif", "raster", "GTiff"),
]

ALL_FORMATS = {f.key: f for f in STYLE_FORMATS + VECTOR_FORMATS + RASTER_FORMATS}


def available_vector_formats():
    """Formaty wektorowe, których sterowniki są dostępne w tej instalacji QGIS/GDAL."""
    drivers = {d.driverName for d in QgsVectorFileWriter.ogrDriverList()}
    return [f for f in VECTOR_FORMATS if f.driver in drivers]


# ------------------------------------------------------------------ nazwy

NAME_LAYER = "layer"
NAME_SOURCE = "source"

_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def sanitize_filename(name):
    """Nazwa bezpieczna dla Windows/Linux/macOS (bez rozszerzenia)."""
    name = _INVALID_CHARS.sub("_", name or "").strip().rstrip(". ")
    if not name:
        name = "layer"
    if name.upper() in _WINDOWS_RESERVED:
        name = f"_{name}"
    return name[:200]


def source_name(layer):
    """Nazwa pliku źródłowego warstwy (bez rozszerzenia) albo nazwa warstwy w pliku wielowarstwowym.

    Zwraca None dla warstw bez pliku (WMS, PostGIS, warstwy tymczasowe itp.).
    """
    try:
        parts = QgsProviderRegistry.instance().decodeUri(layer.providerType(), layer.source())
    except Exception:  # dostawca bez decodeUri - traktujemy jak warstwę bez pliku
        return None
    path = parts.get("path") or ""
    if not path or not os.path.isabs(path):
        return None
    layer_name = parts.get("layerName")
    if layer_name:  # np. plik.gpkg|layername=drogi -> "drogi"
        return str(layer_name)
    base = os.path.basename(path.rstrip("/\\"))
    stem, _ext = os.path.splitext(base)
    return stem or base or None


def base_name(layer, mode, prefix="", suffix=""):
    name = None
    if mode == NAME_SOURCE:
        name = source_name(layer)
    if not name:
        name = layer.name()
    return sanitize_filename(f"{prefix}{name}{suffix}")


def unique_base_names(layers, mode, prefix="", suffix=""):
    """{layer.id(): nazwa} - nazwy niepowtarzalne bez względu na wielkość liter (Windows)."""
    used = set()
    result = {}
    for layer in layers:
        name = base_name(layer, mode, prefix, suffix)
        candidate, n = name, 2
        while candidate.lower() in used:
            candidate = f"{name}_{n}"
            n += 1
        used.add(candidate.lower())
        result[layer.id()] = candidate
    return result


# ------------------------------------------------------------------ opcje


@dataclass
class ExportOptions:
    folder: str
    formats: list = field(default_factory=list)       # klucze z ALL_FORMATS
    name_mode: str = NAME_LAYER
    prefix: str = ""
    suffix: str = ""
    crs: QgsCoordinateReferenceSystem = None          # None = CRS warstwy
    only_selected: bool = False
    encoding: str = "UTF-8"
    subfolders: bool = False                          # podfolder dla każdego formatu
    style_with_data: bool = True                      # QML obok plików danych / styl w GPKG
    gpkg_single_file: bool = False                    # wszystkie warstwy do jednego GeoPackage
    gpkg_file_name: str = "export"
    overwrite: bool = True


@dataclass
class ExportResult:
    written: list = field(default_factory=list)   # ścieżki
    skipped: list = field(default_factory=list)   # (warstwa, powód)
    errors: list = field(default_factory=list)    # (warstwa, komunikat)
    canceled: bool = False


class LayerExporter:
    """Eksport wielu warstw. Komunikaty przez callbacki: progress(i, n, tekst), log(poziom, tekst).

    poziom: 'ok' | 'info' | 'warning' | 'error'.
    """

    def __init__(self, options, project=None, tr=None, progress=None, log=None):
        self.o = options
        self.project = project or QgsProject.instance()
        self.tr = tr or (lambda s: s)
        self.progress = progress or (lambda i, n, text: None)
        self.log = log or (lambda level, text: None)
        self.feedback = QgsFeedback()
        self.result = ExportResult()
        self._written_paths = set()

    def cancel(self):
        self.feedback.cancel()

    # ------------------------------------------------------------ ścieżki

    def _folder_for(self, fmt):
        folder = self.o.folder
        if self.o.subfolders:
            folder = os.path.join(folder, fmt.key)
        os.makedirs(folder, exist_ok=True)
        return folder

    def _path_for(self, fmt, name):
        return os.path.join(self._folder_for(fmt), name + fmt.ext)

    def _rel(self, path):
        try:
            return os.path.relpath(path, self.o.folder)
        except ValueError:  # inny dysk w Windows
            return path

    def _may_write(self, layer, path):
        if path in self._written_paths:
            return False
        if os.path.exists(path) and not self.o.overwrite:
            self.result.skipped.append((layer.name(), path))
            self.log("warning", self.tr("{0}: file exists, skipped ({1})").format(layer.name(), path))
            return False
        return True

    def _ok(self, layer, path):
        self._written_paths.add(path)
        self.result.written.append(path)
        self.log("ok", f"{layer.name()} → {self._rel(path)}")

    def _error(self, layer, message):
        self.result.errors.append((layer.name(), message))
        self.log("error", f"{layer.name()}: {message}")

    # ------------------------------------------------------------ główna pętla

    def run(self, layers):
        formats = [ALL_FORMATS[k] for k in self.o.formats if k in ALL_FORMATS]
        names = unique_base_names(layers, self.o.name_mode, self.o.prefix, self.o.suffix)
        os.makedirs(self.o.folder, exist_ok=True)
        total = len(layers)
        for i, layer in enumerate(layers):
            if self.feedback.isCanceled():
                self.result.canceled = True
                break
            self.progress(i, total, layer.name())
            try:
                self._export_layer(layer, names[layer.id()], formats)
            except Exception as e:  # pojedyncza warstwa nie może przerwać całego eksportu
                self._error(layer, str(e))
        if self.feedback.isCanceled():
            self.result.canceled = True
        self.progress(total, total, "")
        return self.result

    def _export_layer(self, layer, name, formats):
        is_vector = layer.type() == Qgis.LayerType.Vector
        is_raster = layer.type() == Qgis.LayerType.Raster
        for fmt in formats:
            if self.feedback.isCanceled():
                return
            if fmt.kind == "style":
                self._export_style(layer, self._path_for(fmt, name), fmt)
            elif fmt.kind == "vector" and is_vector:
                self._export_vector(layer, name, fmt)
            elif fmt.kind == "raster" and is_raster:
                self._export_raster(layer, name, fmt)

    # ------------------------------------------------------------ style

    def _export_style(self, layer, path, fmt):
        if not self._may_write(layer, path):
            return
        if fmt.key == "sld":
            message, ok = layer.saveSldStyle(path)
        else:
            message, ok = layer.saveNamedStyle(path)
        if ok and os.path.exists(path):
            self._ok(layer, path)
        else:
            self._error(layer, f"{fmt.label}: {message}")

    def _sidecar_qml(self, layer, data_path):
        qml = os.path.splitext(data_path)[0] + ".qml"
        if qml in self._written_paths:
            return
        message, ok = layer.saveNamedStyle(qml)
        if ok:
            self._ok(layer, qml)
        else:
            self._error(layer, f"QML: {message}")

    # ------------------------------------------------------------ wektory

    def _transform(self, layer):
        crs = self.o.crs
        if crs is None or not crs.isValid() or crs == layer.crs() or not layer.isSpatial():
            return None
        return QgsCoordinateTransform(layer.crs(), crs, self.project)

    def _export_vector(self, layer, name, fmt):
        single_gpkg = fmt.key == "gpkg" and self.o.gpkg_single_file
        if single_gpkg:
            path = os.path.join(self._folder_for(fmt), sanitize_filename(self.o.gpkg_file_name) + ".gpkg")
        else:
            path = self._path_for(fmt, name)
            if not self._may_write(layer, path):
                return

        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = fmt.driver
        opts.fileEncoding = self.o.encoding
        opts.layerName = name
        opts.feedback = self.feedback
        if self.o.only_selected:
            if layer.selectedFeatureCount():
                opts.onlySelectedFeatures = True
            else:
                self.log("info", self.tr("{0}: no selected features - exporting all").format(layer.name()))
        transform = self._transform(layer)
        if transform is not None:
            opts.ct = transform
        if fmt.driver in ("DXF", "KML"):
            opts.symbologyExport = Qgis.FeatureSymbologyExport.PerSymbolLayer if fmt.driver == "DXF" \
                else Qgis.FeatureSymbologyExport.PerFeature
            opts.symbologyScale = 1000.0
        if fmt.driver == "DXF":
            opts.skipAttributeCreation = True  # sterownik DXF nie przyjmuje dowolnych pól
        if fmt.driver == "CSV" and layer.isSpatial():
            opts.layerOptions = ["GEOMETRY=AS_WKT"]
        if single_gpkg and os.path.exists(path) and (path in self._written_paths or self.o.overwrite is False):
            # kolejne warstwy do tego samego pliku (albo dopisywanie do istniejącego, gdy bez nadpisywania)
            opts.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
        else:
            opts.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile

        res = QgsVectorFileWriter.writeAsVectorFormatV3(layer, path, self.project.transformContext(), opts)
        error, message = res[0], res[1]
        new_file = res[2] if len(res) > 2 and res[2] else path
        if self.feedback.isCanceled():
            return
        if error != QgsVectorFileWriter.WriterError.NoError:
            self._error(layer, f"{fmt.label}: {message}")
            return
        out_path = new_file.split("|")[0]
        if single_gpkg:
            self._written_paths.add(out_path)
            self.result.written.append(f"{out_path}|layername={name}")
            self.log("ok", f"{layer.name()} → {self._rel(out_path)} [{name}]")
        else:
            self._ok(layer, out_path)

        if self.o.style_with_data:
            if fmt.key in ("gpkg", "sqlite"):
                self._embed_style(layer, out_path, name)
            elif fmt.sidecar:
                self._sidecar_qml(layer, out_path)

    def _embed_style(self, layer, db_path, name):
        """Kopiuje styl warstwy do tabeli layer_styles w GeoPackage/SpatiaLite (styl domyślny)."""
        out = QgsVectorLayer(f"{db_path}|layername={name}", name, "ogr")
        if not out.isValid():
            self._error(layer, self.tr("cannot open exported layer to save its style"))
            return
        doc = QDomDocument()
        message = layer.exportNamedStyle(doc)
        if message:
            self._error(layer, f"QML: {message}")
            return
        ok, message = out.importNamedStyle(doc)
        if not ok:
            self._error(layer, f"QML: {message}")
            return
        message = out.saveStyleToDatabase(name, "Style Exporter", True, "")
        if message:
            self._error(layer, self.tr("style in database: {0}").format(message))
        del out  # zwalnia plik przed zapisem kolejnej warstwy

    # ------------------------------------------------------------ rastry

    def _export_raster(self, layer, name, fmt):
        path = self._path_for(fmt, name)
        if not self._may_write(layer, path):
            return
        provider = layer.dataProvider()
        if provider is None or provider.xSize() <= 0 or provider.ySize() <= 0:
            self.result.skipped.append((layer.name(), path))
            self.log("warning", self.tr("{0}: raster has no raw data (e.g. WMS) - skipped").format(layer.name()))
            return
        pipe = QgsRasterPipe()
        if not pipe.set(provider.clone()):
            self._error(layer, self.tr("cannot read raster data"))
            return
        writer = QgsRasterFileWriter(path)
        writer.setOutputFormat(fmt.driver)
        options = ["COMPRESS=DEFLATE", "TILED=YES", "BIGTIFF=IF_SAFER"]
        if hasattr(writer, "setCreationOptions"):
            writer.setCreationOptions(options)
        else:
            writer.setCreateOptions(options)
        result = writer.writeRaster(pipe, provider.xSize(), provider.ySize(), provider.extent(), provider.crs())
        if self.feedback.isCanceled():
            return
        if result != _RASTER_SUCCESS:
            self._error(layer, f"{fmt.label}: {result}")
            return
        self._ok(layer, path)
        if self.o.style_with_data:
            self._sidecar_qml(layer, path)
