from datetime import date, datetime
from decimal import Decimal

import pytest

from wsdatev.compare import vergleiche
from pathlib import Path

from wsdatev.extf import Buchung, Kopf, lese_buchungsstapel, schreibe_buchungsstapel

# Nur synthetische Daten, keine echten Kunden.
KOPF = Kopf(
    berater_nr=1001, mandant_nr=1, wj_beginn=date(2026, 1, 1), sachkontenlaenge=4,
    datum_von=date(2026, 11, 1), datum_bis=date(2026, 11, 30), bezeichnung="Test VK 11/2026",
)


def _b(nr: str, betrag: str, konto: str = "10000") -> Buchung:
    return Buchung(Decimal(betrag), "S", konto, "8400", date(2026, 11, 5), nr, "Testbuchung")


def test_roundtrip(tmp_path):
    f = schreibe_buchungsstapel(tmp_path / "a.csv", KOPF, [_b("RE-1", "119.00"), _b("RE-2", "5.5")],
                                erstellt=datetime(2026, 12, 10, 12, 0))
    kopf, spalten, zeilen = lese_buchungsstapel(f)
    assert kopf[:5] == ["EXTF", "700", "21", "Buchungsstapel", "12"]
    assert len(kopf) == 31
    assert zeilen[0]["Umsatz (ohne Soll/Haben-Kz)"] == "119,00"
    assert zeilen[1]["Umsatz (ohne Soll/Haben-Kz)"] == "5,50"
    assert zeilen[0]["Belegdatum"] == "0511"
    assert f.read_bytes().count(b"\r\n") == 4


def test_negativer_umsatz_abgelehnt():
    with pytest.raises(ValueError):
        _b("RE-1", "-1")


def test_unbekannte_spalte(tmp_path):
    b = _b("RE-1", "1")
    b.extra["Gibt es nicht"] = "x"
    with pytest.raises(KeyError):
        schreibe_buchungsstapel(tmp_path / "a.csv", KOPF, [b])


def test_vergleich(tmp_path):
    alt = schreibe_buchungsstapel(tmp_path / "alt.csv", KOPF, [_b("RE-1", "10"), _b("RE-2", "20")])
    neu = schreibe_buchungsstapel(tmp_path / "neu.csv", KOPF, [_b("RE-1", "10"), _b("RE-2", "21"), _b("RE-3", "5")])
    arten = sorted(d.art for d in vergleiche(alt, neu))
    assert arten == ["betrag", "nur_neu"]


VORLAGE = Path(__file__).resolve().parents[1] / "config" / "extf_buchungsstapel_kopf.csv"


def test_vorlage_jtl2datev(tmp_path):
    b = _b("RE-1", "10")
    b.extra["KOST1 - Kostenstelle"] = "100"
    f = schreibe_buchungsstapel(tmp_path / "v.csv", KOPF, [b], spalten_vorlage=VORLAGE)
    zeilen = f.read_bytes().decode("cp1252").split("\r\n")
    vorlage = VORLAGE.read_bytes().decode("cp1252").split("\r\n")
    assert zeilen[1] == vorlage[1]                      # Spaltenzeile zeichengleich
    assert len(zeilen[1].split(";")) == 125             # 124 Spalten + abschließendes ;
    assert len(zeilen[2].split(";")) == 125
    _, spalten, daten = lese_buchungsstapel(f)
    assert daten[0]["KOST1 - Kostenstelle"] == "100"


def test_quoting_wie_jtl2datev(tmp_path):
    f = schreibe_buchungsstapel(tmp_path / "q.csv", KOPF, [_b("RE-1", "10")], spalten_vorlage=VORLAGE)
    zeile = f.read_bytes().decode("cp1252").split("\r\n")[2].split(";")
    assert zeile[0] == "10,00"          # Umsatz ohne Quotes
    assert zeile[1] == '"S"'            # Text mit Quotes
    assert zeile[6] == "10000"          # Konto ohne Quotes
    assert zeile[8] == '""'             # leerer BU-Schlüssel mit Quotes
    assert zeile[10] == '"RE-1"'
