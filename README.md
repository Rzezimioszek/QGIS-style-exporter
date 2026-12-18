<p align="center">
  <img src="style_exporter/icon.png" width="72" alt="Style Exporter icon">
</p>

<h1 align="center">Style Exporter for QGIS</h1>

<p align="center">
  <b>Batch export of layer styles and data – one file per layer, in one click.</b><br>
  QML · SLD · GeoPackage · Shapefile · GeoJSON · FlatGeobuf · KML · DXF · CSV · XLSX · GeoTIFF …
</p>

<p align="center">
  <img alt="QGIS 3.34+" src="https://img.shields.io/badge/QGIS-3.34%2B-589632?logo=qgis&logoColor=white">
  <img alt="QGIS 4 / Qt6" src="https://img.shields.io/badge/QGIS%204-Qt6%20ready-589632">
  <img alt="Version" src="https://img.shields.io/badge/version-2.0.0-0052a5">
  <img alt="License GPL-2.0+" src="https://img.shields.io/badge/license-GPL--2.0%2B-lightgrey">
</p>

<p align="center">
  <a href="#english">English</a> · <a href="#polski">Polski</a>
</p>

<p align="center">
  <img src="docs/screenshot_en_light.png" alt="Style Exporter window" width="900">
</p>

---

<a id="english"></a>

## What it does

Style Exporter takes the layers you check in your project and writes each of them to **its own file** –
the style, the data, or both. It is made for real-life projects with dozens or hundreds of layers,
where *Export → Save Features As…* and *Save Style…* one by one would take hours.

| | Formats |
|---|---|
| 🎨 **Styles** | QML (QGIS), SLD (OGC) |
| 📐 **Vector data** | GeoPackage, ESRI Shapefile, GeoJSON, FlatGeobuf, GML, KML, AutoCAD DXF, MapInfo TAB, CSV, MS Excel (XLSX), SpatiaLite |
| 🗺️ **Raster data** | GeoTIFF (DEFLATE compression, tiled, BigTIFF when needed) |

Vector formats are used for vector layers and raster formats for raster layers – you can check both
and export a mixed project in one run. Styles (QML/SLD) are exported for every layer type, including
WMS/WMTS and other web layers.

## Highlights

### Styles that travel with the data
With **Save style with data** on, every exported file gets its style right next to it:

```
roads.shp   roads.dbf   roads.shx   roads.prj
roads.qml   ← QGIS loads it automatically when roads.shp is opened
```

For **GeoPackage** and **SpatiaLite** the style is stored inside the file (table `layer_styles`) as the
default style, so the file is fully self-contained.

### All layers in one GeoPackage
Check **All layers into one GeoPackage**, give the file a name and the whole selection lands in a
single `.gpkg` – each layer as a separate table with its own style. Perfect for handing a project over.

### File names: layer name *or* original file name
Layers are often renamed in a project (`roads.shp` shown as *"Main roads – 2026"*). Choose:

| Mode | Layer *"Main roads – 2026"* from `roads.shp` |
|---|---|
| **Layer name** | `Main roads – 2026.qml` |
| **Source file name** | `roads.qml` – matches the original data, ready to be reused in another project |

Layers without a file (memory layers, WMS, PostGIS…) always use the layer name. A **prefix** and
**suffix** can be added (`p_roads_v2.qml`), a live preview shows the result. Characters not allowed in
file names (`/ \ : * ? " < > |`) are replaced and duplicate names get `_2`, `_3`… so nothing is
overwritten by accident.

### Comfortable with hundreds of layers
- **Resizable window** that remembers its size, split panels and all options,
- **filter** by name, source file, group or type (several words = all must match),
- **natural sorting** (`layer9` before `layer10`) with an **Ignore case** option:

  | Ignore case ✔ | Ignore case ✘ |
  |---|---|
  | A1, a2, B1, b2, C1, c2 | A1, B1, C1, a2, b2, c2 |

- click a column header to sort by name, type, source file, group, or back to project order (`#`),
- **Check all / Uncheck all / Invert** act on the layers visible after filtering,
- **From Layers panel** checks exactly the layers selected in the QGIS *Layers* panel,
- **Space** toggles all highlighted rows, double click toggles one row,
- the list refreshes by itself when layers are added, removed or renamed – checks are kept.

### Export options
| Option | Description |
|---|---|
| Reproject to | Transform vector data to the chosen CRS (rasters keep their own CRS) |
| Only selected features | Export just the selection; layers with no selection are exported completely |
| Encoding | UTF-8 by default; windows-1250, ISO-8859-2 and others available |
| Subfolder for each format | `qml/`, `sld/`, `shp/`, `gpkg/`, `tif/` … instead of one flat folder |
| Overwrite existing files | Off = existing files are skipped and listed in the log |

### Progress and log
The export runs with a progress bar and can be **cancelled** at any time. A colour-coded log lists
every written file, skipped file and error – an error in one layer never stops the others. When
done, **Open folder** takes you straight to the results.

<p align="center">
  <img src="docs/screenshot_en_dark.png" alt="Style Exporter – dark theme" width="760"><br>
  <i>Light and dark theme follow the QGIS interface.</i>
</p>

## How to use

1. Open **Plugins → Style Exporter → Export layer styles and data** (or click the toolbar icon).
2. Check the layers to export – use the filter, sorting or **From Layers panel**.
3. Choose **Styles** and/or **Data** formats.
4. Set the **options** and the **file names** mode.
5. Pick the **output folder** and click **Export**.

The window is non-modal – you can keep working in QGIS, select features or change styles and export
again without closing it.

## Installation

**From QGIS:** *Plugins → Manage and Install Plugins…* → search for **Style Exporter** → *Install*.

**From ZIP:** download a release, then *Plugins → Manage and Install Plugins… → Install from ZIP*.

**Requirements:** QGIS 3.34 or newer, including QGIS 4 (Qt6). Available formats depend on the GDAL
drivers in your QGIS installation – formats with a missing driver are hidden.

## Good to know

- **Shapefile** limits field names to 10 characters and one geometry type per file – layers breaking
  these rules are reported in the log.
- **DXF** stores geometry only (no attribute table) – the DXF driver does not accept custom fields.
  Symbology is exported per symbol layer.
- **KML** carries the layer symbology per feature.
- **CSV** stores geometry as WKT in a `WKT` column.
- Rasters from web services (WMS, WMTS, XYZ) have no raw data and are skipped in GeoTIFF export;
  their styles are exported normally.

## For developers

```
style_exporter/
├── style_exporter.py   plugin entry (menu, toolbar)
├── dialog.py           window, settings, export run
├── layers.py           layer list model, filter, natural / case-insensitive sorting
├── exporter.py         export core (no GUI) – styles, vector and raster writers, file naming
├── i18n.py             English / Polish strings (follows the QGIS language)
├── style.qss           light / dark theme
└── icons/              SVG icons used by the theme
```

Build the package for plugins.qgis.org (validates metadata and Python syntax):

```bash
python build_zip.py          # → dist/style_exporter-<version>.zip
```

Bug reports and ideas: [GitHub Issues](https://github.com/Rzezimioszek/QGIS-style-exporter/issues).
Many 2.0 features come from user feedback – thank you!

---

<a id="polski"></a>

## 🇵🇱 Po polsku

**Style Exporter** zapisuje style i dane wielu warstw jednym kliknięciem – każdą warstwę do
osobnego pliku. Interfejs wtyczki jest po polsku, gdy QGIS działa w języku polskim.

<p align="center">
  <img src="docs/screenshot_pl_light.png" alt="Style Exporter – interfejs polski" width="760">
</p>

**Co eksportuje**
- **style:** QML (QGIS), SLD (OGC) – dla każdego typu warstwy, także WMS/WMTS,
- **dane wektorowe:** GeoPackage, ESRI Shapefile, GeoJSON, FlatGeobuf, GML, KML, AutoCAD DXF,
  MapInfo TAB, CSV, MS Excel (XLSX), SpatiaLite,
- **dane rastrowe:** GeoTIFF (kompresja DEFLATE, kafle).

**Najważniejsze możliwości**
- **Styl razem z danymi** – `drogi.qml` obok `drogi.shp`, w GeoPackage/SpatiaLite styl zapisany
  w pliku jako domyślny; QGIS wczytuje go automatycznie.
- **Wszystkie warstwy do jednego GeoPackage** – każda warstwa jako osobna tabela z własnym stylem.
- **Nazwy plików** jak nazwa warstwy **albo jak oryginalny plik źródłowy** (warstwa „Drogi główne”
  z pliku `drogi.shp` → `drogi.qml`), z przedrostkiem i przyrostkiem, podglądem nazwy,
  zamianą niedozwolonych znaków i bez nadpisywania przy powtarzających się nazwach.
- **Setki warstw bez problemu** – okno z możliwością powiększania, filtr, sortowanie naturalne
  z opcją **Ignoruj wielkość liter** (A1, a2, B1, b2), kolumny typ / plik źródłowy / grupa,
  zaznaczanie widocznych, odwracanie, przejęcie zaznaczenia z panelu **Warstwy**, Spacja.
- **Opcje** – przeliczanie układu współrzędnych, tylko zaznaczone obiekty, kodowanie znaków,
  podfolder dla każdego formatu, nadpisywanie lub pomijanie istniejących plików.
- **Postęp i dziennik** – pasek postępu z możliwością przerwania, kolorowy dziennik zapisanych plików
  i błędów, przycisk „Otwórz folder”; błąd jednej warstwy nie przerywa eksportu.
- Motyw jasny i ciemny, zgodność z **QGIS 3.34+ i QGIS 4 (Qt6)**.

**Jak używać:** *Wtyczki → Style Exporter → Eksport stylów i danych warstw* → zaznacz warstwy →
wybierz formaty stylów i danych → ustaw opcje i nazwy → wskaż folder → **Eksportuj**.

**Warto wiedzieć:** Shapefile skraca nazwy pól do 10 znaków; DXF zapisuje tylko geometrię;
rastry z usług (WMS, WMTS) nie mają danych źródłowych i są pomijane przy zapisie do GeoTIFF
(ich style eksportują się normalnie).

---

<p align="center">
  © 2024–2026 Łukasz Świątek · <a href="style_exporter/LICENSE">GPL-2.0-or-later</a> ·
  <a href="https://github.com/Rzezimioszek">github.com/Rzezimioszek</a>
</p>
