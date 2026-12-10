"""Lesender Zugriff auf die JTL-WS-Datenbank über das vorhandene jtl_query.ps1.

Das Skript auf dem WS-PC kennt die (DPAPI-verschlüsselten) Zugangsdaten und lässt nur
SELECT/WITH zu. Wir übergeben eine SQL-Datei und lesen die CSV zurück. Ziel ist fest
die WS-Instanz; die Fulfillment-Instanz (FF) wird nie angesprochen.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from datetime import date
from importlib import resources
from pathlib import Path

STANDARD_SKRIPT = Path(r"C:\Sammelordner_Team\_tools\jtl_query.ps1")


def sql_vorlage(name: str, **werte: object) -> str:
    """SQL aus ``wsdatev/sql`` laden und Platzhalter sicher füllen (nur Zahlen und Datumswerte)."""
    text = resources.files("wsdatev").joinpath("sql", name).read_text(encoding="utf-8")
    sicher: dict[str, str] = {}
    for k, v in werte.items():
        if isinstance(v, date):
            sicher[k] = v.strftime("%Y%m%d")
        elif isinstance(v, (list, tuple)):
            if not all(isinstance(i, int) for i in v):
                raise ValueError(f"{k}: nur ganze Zahlen erlaubt")
            sicher[k] = ",".join(str(i) for i in v)
        elif isinstance(v, int):
            sicher[k] = str(v)
        else:
            raise ValueError(f"{k}: Typ {type(v).__name__} nicht erlaubt")
    sql = text.format(**sicher)
    if re.search(r"\b(insert|update|delete|merge|drop|alter|exec|create)\b", sql, re.I):
        raise ValueError("Nur lesende Abfragen erlaubt")
    return sql


def abfrage_csv(sql: str, ziel: Path, skript: Path = STANDARD_SKRIPT) -> Path:
    """SQL über jtl_query.ps1 -Ziel WS ausführen, Ergebnis als CSV nach ``ziel``."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as fh:
        fh.write(sql)
        sql_datei = fh.name
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(skript),
             "-Ziel", "WS", "-File", sql_datei, "-OutCsv", str(ziel)],
            capture_output=True, text=True, timeout=1200,
        )
    finally:
        Path(sql_datei).unlink(missing_ok=True)
    if r.returncode != 0 or not ziel.exists():
        raise RuntimeError(f"jtl_query.ps1 fehlgeschlagen ({r.returncode}): {(r.stderr or r.stdout)[-500:]}")
    return ziel
