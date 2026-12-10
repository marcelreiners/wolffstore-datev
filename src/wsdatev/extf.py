"""DATEV-Format (EXTF) Buchungsstapel schreiben.

Aufbau einer EXTF-Datei:
  Zeile 1: Kopfzeile (Metadaten: Formatversion, Berater, Mandant, Zeitraum ...)
  Zeile 2: Spaltenüberschriften
  ab Zeile 3: Buchungssätze

Die Spaltenliste (Buchungsstapel Formatversion 12: 124 Spalten) stammt aus Zeile 2 eines
echten JTL2Datev-Exports (24.11.2026) und liegt in ``config/extf_buchungsstapel_kopf.csv``
(Berater/Mandant dort auf 0 gesetzt; die echten Werte kommen aus config.yaml).
Werte werden per Spaltenname gesetzt; nicht belegte Spalten bleiben leer.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ENCODING = "cp1252"  # DATEV erwartet ANSI (Windows-1252)
SEP = ";"

# Zahlfelder stehen ohne Anführungszeichen, alle übrigen (Text) Felder in Anführungszeichen,
# auch wenn sie leer sind. So schreibt es JTL2Datev (geprüft an der VK-Datei 11/2026).
ZAHL_SPALTEN = {
    "Umsatz (ohne Soll/Haben-Kz)", "Kurs", "Basis-Umsatz", "Konto", "Gegenkonto (ohne BU-Schlüssel)",
    "Belegdatum", "Skonto", "Postensperre", "Diverse Adressnummer", "Geschäftspartnerbank",
    "Sachverhalt", "Zinssperre", "Kost-Menge", "EU-Steuersatz (Bestimmung)", "Sachverhalt L+L",
    "Funktionsergänzung L+L", "BU 49 Hauptfunktionstyp", "BU 49 Hauptfunktionsnummer",
    "BU 49 Funktionsergänzung", "Stück", "Gewicht", "Zahlweise", "Veranlagungsjahr",
    "Zugeordnete Fälligkeit", "Skontotyp", "Buchungstyp", "Ust-Schlüssel (Anzahlungen)",
    "Sachverhalt L+L (Anzahlungen)", "EU-Steuersatz (Anzahlungen)", "Erlöskonto (Anzahlungen)",
    "KOST-Datum", "Skontosperre", "Beteiligtennummer", "Postensperre bis", "Kennzeichen SoBil-Buchung",
    "Festschreibung", "Leistungsdatum", "Datum Zuord.Steuerperiode", "Fälligkeit",
    "Generalumkehr (GU)", "Steuersatz", "BVV-Postion", "EU-Steuersatz (Ursprung)",
}


def _feld(spalte: str, wert: str) -> str:
    if spalte in ZAHL_SPALTEN:
        return wert
    return '"' + wert.replace('"', '""') + '"'


# Basisspalten am Anfang jedes Buchungsstapels (Reihenfolge laut DATEV-Format).
BASIS_SPALTEN = [
    "Umsatz (ohne Soll/Haben-Kz)",
    "Soll/Haben-Kennzeichen",
    "WKZ Umsatz",
    "Kurs",
    "Basis-Umsatz",
    "WKZ Basis-Umsatz",
    "Konto",
    "Gegenkonto (ohne BU-Schlüssel)",
    "BU-Schlüssel",
    "Belegdatum",
    "Belegfeld 1",
    "Belegfeld 2",
    "Skonto",
    "Buchungstext",
]


@dataclass
class Buchung:
    umsatz: Decimal                 # immer positiv; Richtung über soll_haben
    soll_haben: str                 # "S" oder "H"
    konto: str
    gegenkonto: str
    belegdatum: date
    belegfeld1: str
    buchungstext: str = ""
    bu_schluessel: str = ""
    wkz: str = "EUR"
    belegfeld2: str = ""
    extra: dict[str, str] = field(default_factory=dict)  # weitere Spalten per Name, z. B. KOST1

    def __post_init__(self) -> None:
        if self.soll_haben not in ("S", "H"):
            raise ValueError("soll_haben muss 'S' oder 'H' sein")
        if self.umsatz < 0:
            raise ValueError("umsatz muss positiv sein; Richtung über soll_haben")

    def as_row(self) -> dict[str, str]:
        row = {
            "Umsatz (ohne Soll/Haben-Kz)": fmt_betrag(self.umsatz),
            "Soll/Haben-Kennzeichen": self.soll_haben,
            "WKZ Umsatz": self.wkz,
            "Konto": self.konto,
            "Gegenkonto (ohne BU-Schlüssel)": self.gegenkonto,
            "BU-Schlüssel": self.bu_schluessel,
            "Belegdatum": self.belegdatum.strftime("%d%m"),
            "Belegfeld 1": self.belegfeld1,
            "Belegfeld 2": self.belegfeld2,
            "Buchungstext": self.buchungstext[:60],
        }
        row.update(self.extra)
        return row


@dataclass
class Kopf:
    berater_nr: int
    mandant_nr: int
    wj_beginn: date
    sachkontenlaenge: int
    datum_von: date
    datum_bis: date
    bezeichnung: str
    diktatkuerzel: str = ""
    herkunft: str = "WS"           # Herkunft-Kz, 2 Zeichen (JTL2Datev nutzt "JE")
    exportiert_von: str = "wsdatev"
    festschreibung: int = 0
    wkz: str = "EUR"
    formatversion: int = 12        # wie die bisherigen JTL2Datev-Exporte

    def zeile(self, erstellt: datetime) -> str:
        """Kopfzeile, Feldfolge und Quoting wie im JTL2Datev-Export vom 24.11.2026 (31 Felder)."""
        q = lambda t: f'"{t}"'
        felder = [
            q("EXTF"), "700", "21", q("Buchungsstapel"), str(self.formatversion),
            erstellt.strftime("%Y%m%d%H%M%S%f")[:17], "", q(self.herkunft), q(self.exportiert_von), q(""),
            str(self.berater_nr), str(self.mandant_nr), self.wj_beginn.strftime("%Y%m%d"),
            str(self.sachkontenlaenge), self.datum_von.strftime("%Y%m%d"),
            self.datum_bis.strftime("%Y%m%d"), q(self.bezeichnung[:30]), self.diktatkuerzel,
            "1", "0", str(self.festschreibung), q(self.wkz),
            "", q(""), "", "", q(""), "", "", q(""), q(""),
        ]
        assert len(felder) == 31
        return SEP.join(felder)


def fmt_betrag(v: Decimal) -> str:
    return f"{v.quantize(Decimal('0.01')):f}".replace(".", ",")


def lade_spalten(vorlage: Path | None) -> tuple[list[str], bool]:
    """Spaltennamen aus Zeile 2 der Vorlage; zweiter Wert: endet die Zeile mit ';'."""
    if vorlage and vorlage.exists():
        zeilen = vorlage.read_bytes().decode(ENCODING).splitlines()
        if len(zeilen) >= 2:
            namen = zeilen[1].split(SEP)
            abschluss = namen[-1] == ""
            return (namen[:-1] if abschluss else namen), abschluss
    return list(BASIS_SPALTEN), False


def schreibe_buchungsstapel(
    ziel: Path,
    kopf: Kopf,
    buchungen: list[Buchung],
    spalten_vorlage: Path | None = None,
    erstellt: datetime | None = None,
) -> Path:
    spalten, abschluss = lade_spalten(spalten_vorlage)
    unbekannt = {k for b in buchungen for k, v in b.as_row().items() if v and k not in spalten}
    if unbekannt:
        raise KeyError(f"Spalten nicht in der Vorlage: {sorted(unbekannt)}")

    buf = io.StringIO()
    buf.write(kopf.zeile(erstellt or datetime.now()) + "\r\n")
    buf.write(SEP.join(spalten) + (SEP if abschluss else "") + "\r\n")
    for b in buchungen:
        row = b.as_row()
        felder = [_feld(sp, row.get(sp, "")) for sp in spalten]
        buf.write(SEP.join(felder) + (SEP if abschluss else "") + "\r\n")

    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_bytes(buf.getvalue().encode(ENCODING, errors="replace"))
    return ziel


def lese_buchungsstapel(pfad: Path) -> tuple[list[str], list[str], list[dict[str, str]]]:
    """Kopf, Spalten und Zeilen einer EXTF-Datei lesen (für den Abgleich)."""
    with pfad.open(encoding=ENCODING, newline="") as fh:
        zeilen = list(csv.reader(fh, delimiter=SEP))
    if len(zeilen) < 2 or not zeilen[0] or zeilen[0][0].strip('"') not in ("EXTF", "DTVF"):
        raise ValueError(f"{pfad} ist keine EXTF/DTVF-Datei")
    kopf, spalten = zeilen[0], zeilen[1]
    daten = [dict(zip(spalten, z)) for z in zeilen[2:] if any(z)]
    return kopf, spalten, daten
