"""Kontierung = Grundlage aus JTL2Datev (config/kontierung_jtl2datev.yaml) plus eigene Änderungen.

Änderungen aus der Oberfläche landen in ``config/einstellungen.yaml`` und überlagern die
Grundlage abschnittsweise (Dictionaries werden zusammengeführt, alles andere ersetzt). So bleibt
die aus JTL2Datev übernommene Datei unverändert und nachvollziehbar.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

AENDERUNGEN = Path("config/einstellungen.yaml")


# Tabellen, die die Oberfläche immer vollständig speichert: ersetzen statt zusammenführen,
# damit gelöschte Zeilen auch gelöscht bleiben
ERSETZEN = {("debitor_je_zahlungsart",), ("vk", "oss_konten"), ("vk", "inland_konten")}


def zusammenfuehren(basis: Any, ueber: Any, pfad: tuple[str, ...] = ()) -> Any:
    if isinstance(basis, dict) and isinstance(ueber, dict) and pfad not in ERSETZEN:
        out = dict(basis)
        for k, v in ueber.items():
            out[k] = zusammenfuehren(basis.get(k), v, pfad + (str(k),)) if k in basis else copy.deepcopy(v)
        return out
    return copy.deepcopy(ueber)


def lade_yaml(p: Path) -> dict[str, Any]:
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}


def lade_kontierung(basis: Path, aenderungen: Path | None = None) -> dict[str, Any]:
    aenderungen = aenderungen if aenderungen is not None else basis.parent / AENDERUNGEN.name
    k = zusammenfuehren(lade_yaml(basis), lade_yaml(aenderungen))
    # Schlüssel der Zahlungsart-Tabelle einheitlich als Text
    k["debitor_je_zahlungsart"] = {str(a): str(b) for a, b in (k.get("debitor_je_zahlungsart") or {}).items()
                                   if b not in (None, "")}
    return k


def speichere_aenderung(abschnitt: str, wert: Any, aenderungen: Path = AENDERUNGEN) -> None:
    daten = lade_yaml(aenderungen)
    daten[abschnitt] = wert
    aenderungen.parent.mkdir(parents=True, exist_ok=True)
    aenderungen.write_text("# Änderungen aus der Oberfläche (wsdatev einstellungen); überlagern kontierung_jtl2datev.yaml\n"
                           + yaml.safe_dump(daten, allow_unicode=True, sort_keys=True), encoding="utf-8")
