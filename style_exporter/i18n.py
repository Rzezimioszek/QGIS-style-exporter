# -*- coding: utf-8 -*-
"""Proste tłumaczenia interfejsu: angielski (bazowy) i polski - wybór wg języka QGIS."""
from qgis.core import QgsApplication, QgsSettings

PL = {
    # okno
    "Style Exporter": "Style Exporter",
    "&Style Exporter": "&Style Exporter",
    "Layers": "Warstwy",
    "Filter layers…": "Filtruj warstwy…",
    "Ignore case": "Ignoruj wielkość liter",
    "Sort A→Z / a→z together, e.g. A1, a2, B1, b2": "Sortuj razem wielkie i małe litery, np. A1, a2, B1, b2",
    "Name": "Nazwa",
    "Type": "Typ",
    "Source file": "Plik źródłowy",
    "Group": "Grupa",
    "Check all": "Zaznacz wszystkie",
    "Uncheck all": "Odznacz wszystkie",
    "Invert": "Odwróć",
    "From Layers panel": "Z panelu Warstwy",
    "Check the layers selected in the QGIS Layers panel": "Zaznacz warstwy wybrane w panelu Warstwy QGIS",
    "Refresh": "Odśwież",
    "Buttons work on the layers visible after filtering": "Przyciski działają na warstwach widocznych po filtrowaniu",
    "{0} of {1} layers checked": "Zaznaczono {0} z {1} warstw",
    "Styles": "Style",
    "Data": "Dane",
    "Vector": "Wektor",
    "Raster": "Raster",
    "Options": "Opcje",
    "File names": "Nazwy plików",
    "Layer name": "Nazwa warstwy",
    "Source file name": "Nazwa pliku źródłowego",
    "Use the original file name (e.g. roads.shp → roads.qml), so styles match the data files "
    "when reused in another project. Layers without a file use the layer name.":
        "Użyj oryginalnej nazwy pliku (np. drogi.shp → drogi.qml), aby style pasowały do plików danych "
        "w innym projekcie. Warstwy bez pliku dostają nazwę warstwy.",
    "Prefix": "Przedrostek",
    "Suffix": "Przyrostek",
    "Example: {0}": "Przykład: {0}",
    "Output folder": "Folder zapisu",
    "Choose output folder": "Wybierz folder zapisu",
    "Subfolder for each format": "Podfolder dla każdego formatu",
    "Save style with data": "Zapisz styl razem z danymi",
    "QML next to files, inside GeoPackage/SpatiaLite": "QML obok plików, w GeoPackage/SpatiaLite",
    "QGIS loads such a style automatically when the file is opened":
        "QGIS wczyta taki styl automatycznie przy otwieraniu pliku",
    "All layers into one GeoPackage": "Wszystkie warstwy do jednego GeoPackage",
    "File name": "Nazwa pliku",
    "Only selected features": "Tylko zaznaczone obiekty",
    "Layers without selection are exported completely": "Warstwy bez zaznaczenia są eksportowane w całości",
    "Reproject to": "Przelicz do układu",
    "Rasters are saved in their own CRS": "Rastry zapisywane są w swoim układzie",
    "Encoding": "Kodowanie",
    "Overwrite existing files": "Nadpisuj istniejące pliki",
    "Export": "Eksportuj",
    "Cancel": "Anuluj",
    "Close": "Zamknij",
    "Open folder": "Otwórz folder",
    "Log": "Dziennik",
    "Clear": "Wyczyść",
    # komunikaty
    "Check at least one layer.": "Zaznacz co najmniej jedną warstwę.",
    "Choose at least one style or data format.": "Wybierz co najmniej jeden format stylu lub danych.",
    "Choose the output folder.": "Wybierz folder zapisu.",
    "Exporting {0}/{1}: {2}": "Eksport {0}/{1}: {2}",
    "Export canceled.": "Eksport przerwany.",
    "Done: {0} files, {1} errors, {2} skipped.": "Gotowe: {0} plików, {1} błędów, {2} pominiętych.",
    "Saved {0} files in {1}": "Zapisano {0} plików w {1}",
    "Export finished with errors - see the plugin log.": "Eksport zakończony z błędami - szczegóły w dzienniku wtyczki.",
    "Vector formats are skipped for raster layers and vice versa.":
        "Formaty wektorowe są pomijane dla rastrów i odwrotnie.",
    "{0}: file exists, skipped ({1})": "{0}: plik istnieje, pominięto ({1})",
    "{0}: no selected features - exporting all": "{0}: brak zaznaczonych obiektów - eksport całości",
    "cannot open exported layer to save its style": "nie można otworzyć wyeksportowanej warstwy, by zapisać styl",
    "style in database: {0}": "styl w bazie: {0}",
    "{0}: raster has no raw data (e.g. WMS) - skipped": "{0}: raster bez danych źródłowych (np. WMS) - pominięto",
    "cannot read raster data": "nie można odczytać danych rastra",
    "Export layer styles and data": "Eksport stylów i danych warstw",
    "vector": "wektor",
    "raster": "raster",
    "mesh": "siatka",
    "vector tiles": "kafle wektorowe",
    "point cloud": "chmura punktów",
    "other": "inna",
}

_lang = None


def language():
    global _lang
    if _lang is None:
        try:
            locale = QgsApplication.locale()  # język interfejsu QGIS (z uwzględnieniem nadpisania)
        except Exception:  # starsze API
            locale = QgsSettings().value("locale/userLocale", "") or ""
        _lang = str(locale)[:2].lower()
    return _lang


def tr(text):
    if language() == "pl":
        return PL.get(text, text)
    return text
