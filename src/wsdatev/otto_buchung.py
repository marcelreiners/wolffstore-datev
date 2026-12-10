"""OTTO-Zahlungsseite aus dem Kontoauszug des OTTO-Partnerportals (CSV).

Datei: Kontoauszug_JJJJ-MM-01_JJJJ-MM-TT.csv, UTF-8, ';', ohne Anführungszeichen,
Rechnungsnummer in einfachen Hochkommas, Datum JJJJ-MM-TT, Beträge deutsch (1.234,56).
Zeilen ohne Vorgangstyp oder Buchungsdatum (Anfangs-/Endsaldo) werden übersprungen.

Nachgebaut nach dem JTL2Datev-Stapel 10/2026 (Konto 1865, eine Buchung je Dateizeile):
- SALE -> Debitor (S), SALE_REFUND -> Debitor (H), jeweils mit dem Nennbetrag;
  Ratenaufschlag als eigene Zeile gegen 7110 mit derselben Belegnummer.
- COMMISSION, PAYMENTFEE, SERVICE und deren Reversals -> 5905 mit BU 401.
- FINANCING_FEE_INVOICE -> 7110 (nur Ratenaufschlag).
- VAT_CORRECTION, VAT_REFUND -> 3630.
- PARTNER_PAYOUT -> 1461, Belegfeld leer, Text „Auszahlung“.
Belegdatum = Buchungsdatum; Belegfeld 1 = Rechnungsnummer, sonst Auftragsnummer.
Ausnahme (JTL2Datev): Erstattung, deren E-DE-Nummer in JTL nicht als Gutschrift existiert, und
zum Auftrag gibt es eine interne JTL-Gutschrift (nicht storniert) vom Buchungstag -> deren Nummer.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from wsdatev.extf import Buchung

DEBITOR, GEBUEHR, ZINSEN, UST, AUSZAHLUNG = "debitor", "gebuehren", "zinsen", "korrektur_ust", "auszahlung_bank"
TYPEN = {
    "SALE": DEBITOR, "SALE_REFUND": DEBITOR,
    "COMMISSION": GEBUEHR, "COMMISSION_REVERSAL": GEBUEHR,
    "PAYMENTFEE": GEBUEHR, "PAYMENTFEE_REFUND": GEBUEHR, "SERVICE": GEBUEHR,
    "FINANCING_FEE_INVOICE": ZINSEN,
    "VAT_CORRECTION": UST, "VAT_REFUND": UST,
    "PARTNER_PAYOUT": AUSZAHLUNG,
}


@dataclass
class Befund:
    art: str
    text: str
    betrag: Decimal = Decimal(0)


def _dez(s: str) -> Decimal:
    s = (s or "").strip()
    return Decimal(s.replace(".", "").replace(",", ".")) if s else Decimal(0)


def lese_kontoauszug(pfad: Path) -> list[dict[str, str]]:
    with pfad.open(encoding="utf-8-sig", newline="") as fh:
        return [z for z in csv.DictReader(fh, delimiter=";") 
                if (z.get("Vorgangstyp") or "").strip() and (z.get("Buchungsdatum") or "").strip()]


def baue_buchungen(zeilen: Iterable[dict[str, str]], konten: dict[str, Any], von: date,
                   bis: date, gutschriften: Iterable[dict[str, str]] = ()) -> tuple[list[Buchung], list[Befund]]:
    k = {a: str(b) for a, b in konten.items()}
    extern: set[str] = set()
    intern: dict[tuple[str, date], str] = {}
    for g in gutschriften:
        if (g.get("extern") or "0").strip() not in ("0", ""):
            extern.add(g["gutschrift"].strip())
        elif (g.get("storno") or "0").strip() in ("0", "") and g.get("auftrag") and g.get("datum"):
            intern.setdefault((g["auftrag"].strip(), date.fromisoformat(g["datum"].strip()[:10])),
                              g["gutschrift"].strip())
    geld = k["geldkonto"]
    buchungen: list[Buchung] = []
    befunde: list[Befund] = []

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str, bu: str = "") -> None:
        if betrag:
            buchungen.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H", konto=geld,
                                     gegenkonto=gegen, belegdatum=tag, belegfeld1=beleg[:36],
                                     buchungstext=text, bu_schluessel=bu, wkz=""))

    for z in zeilen:
        typ = z["Vorgangstyp"].strip()
        tag = date.fromisoformat(z["Buchungsdatum"].strip()[:10])
        if not (von <= tag <= bis):
            continue
        nenn, rate = _dez(z.get("Nennbetrag (Euro)", "")), _dez(z.get("Ratenaufschlag (Euro)", ""))
        art = TYPEN.get(typ)
        if art is None:
            befunde.append(Befund("fehler", f"Unbekannter OTTO-Vorgangstyp {typ}", nenn))
            continue
        nr = (z.get("Rechnungsnummer") or "").strip().strip("'")
        auftrag = (z.get("Auftragsnummer") or "").strip()
        beleg = nr or auftrag
        if typ == "SALE_REFUND" and nr and nr not in extern and (auftrag, tag) in intern:
            beleg = intern[(auftrag, tag)]
        if art == AUSZAHLUNG:
            buche(nenn, k[AUSZAHLUNG], tag, "", "Auszahlung")
        elif art == GEBUEHR:
            buche(nenn, k[GEBUEHR], tag, beleg, "OTTO Gebühr", k.get("gebuehren_bu", ""))
        elif art == UST:
            buche(nenn, k[UST], tag, beleg, "OTTO USt-Korrektur")
        elif art == ZINSEN:
            buche(nenn + rate, k[ZINSEN], tag, beleg, "OTTO Ratenzahlung")
            continue
        else:
            buche(nenn, k[DEBITOR], tag, beleg, "OTTO")
        if art != ZINSEN:
            buche(rate, k[ZINSEN], tag, beleg, "OTTO Ratenaufschlag")
    return buchungen, befunde
