#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Paczka ZIP wtyczki Style Exporter do repozytorium QGIS (plugins.qgis.org).

Do paczki trafiają wyłącznie pliki z białej listy. Sprawdzane są: metadane, składnia .py
i enumy QGIS bez zakresu (np. Qgis.Warning zamiast Qgis.MessageLevel.Warning).

Użycie (z folderu repozytorium):
    python build_zip.py                 # dist/style_exporter-<wersja>.zip
    python build_zip.py --out C:/paczki
Skrypt nie jest częścią paczki.
"""
import argparse
import configparser
import os
import re
import sys
import zipfile

PLUGIN = "style_exporter"
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, PLUGIN)
FILES = ["__init__.py", "style_exporter.py", "dialog.py", "exporter.py", "layers.py", "i18n.py",
         "style.qss", "metadata.txt", "LICENSE", "icon.png", "icon32.png",
         "icons/chevron_dark.svg", "icons/chevron_light.svg", "icons/check.svg"]
UNSCOPED = re.compile(r"\bQgis\.(Info|Warning|Critical|Success|NoLevel)\b")


def main():
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--out", default=os.path.join(HERE, "dist"))
    args = parser.parse_args()

    meta = configparser.ConfigParser(interpolation=None)
    meta.read(os.path.join(SRC, "metadata.txt"), encoding="utf-8")
    general = meta["general"]
    for key in ("name", "version", "qgisMinimumVersion", "description", "about", "author", "email",
                "repository"):
        if not general.get(key, "").strip():
            sys.exit(f"BŁĄD: brak '{key}' w metadata.txt")

    problems = []
    for rel in FILES:
        path = os.path.join(SRC, rel)
        if not os.path.isfile(path):
            problems.append(f"brak pliku {rel}")
            continue
        if rel.endswith(".py"):
            with open(path, encoding="utf-8") as f:
                source = f.read()
            try:
                compile(source, rel, "exec")
            except SyntaxError as e:
                problems.append(f"{rel}: {e}")
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    m = UNSCOPED.search(line)
                    if m:
                        problems.append(f"{rel}:{n}: Qgis.{m.group(1)} -> Qgis.MessageLevel.{m.group(1)}")
    if problems:
        sys.exit("BŁĄD:\n  " + "\n  ".join(problems))

    os.makedirs(args.out, exist_ok=True)
    out = os.path.join(args.out, f"{PLUGIN}-{general['version']}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in FILES:
            z.write(os.path.join(SRC, rel), f"{PLUGIN}/{rel}")
    print(f"{general['name']} {general['version']}: {len(FILES)} plików -> {out}")


if __name__ == "__main__":
    main()
