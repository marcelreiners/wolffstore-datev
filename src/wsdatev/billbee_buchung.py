"""Billbee (Amazon-Konto wolffstore_gmbh): Rechnungen und Gutschriften wie der bisherige Billbee-DATEV-Export.

Aufbau des alten Exports (07–11/2026):
- eine Zeile je Beleg, Konto = Sammeldebitor 22022, Gegenkonto 4400 (ohne BU); Drittland (z. B. GB) 4120.
  EU-Ausland (AT, NL …) ebenfalls 4400, nur mit Ländercode in „EU-Land und UStID (Bestimmung)“.
- Rechnung S, Gutschrift H (gleicher Nummernkreis); Belegfeld 1 = Billbee-Belegnummer.
- Auftragsnummer = Amazon-Bestellnummer, bei Gutschrift mit „-GS“; Zusatzinfo DistrCtryCode = DE;
  Herkunft-Kz WK, Festschreibung 1, Leistungsdatum; WKZ EUR. Buchungstext (Kundenname) lassen wir leer.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Iterable

from wsdatev.extf import Buchung

EU = {"AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "EL", "HR", "HU", "IE", "IT", "LT",
      "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK", "XI", "MC"}


def _datum(s: Any) -> date | None:
    if not s:
        return None
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")[:19]).date()


def ist_gutschrift(r: dict[str, Any]) -> bool:
    return bool(r.get("IsCancelation")) or Decimal(str(r.get("TotalGross") or 0)) < 0 or \
        str(r.get("Type") or "").lower() in ("creditnote", "cancellation", "storno", "2")


def baue_buchungen(rechnungen: Iterable[dict[str, Any]], konten: dict[str, Any], von: date, bis: date,
                   ausschluss_bestellungen: set[str] | None = None) -> tuple[list[Buchung], list[str]]:
    k = {a: str(b) for a, b in konten.items()}
    aus = ausschluss_bestellungen or set()
    out: list[Buchung] = []
    hinweise: list[str] = []
    for r in sorted(rechnungen, key=lambda x: int(x.get("InvoiceNumber") or 0)):
        tag = _datum(r.get("InvoiceDate"))
        if tag is None or not (von <= tag <= bis):
            continue
        betrag = abs(Decimal(str(r.get("TotalGross") or 0)))
        if not betrag:
            continue
        gs = ist_gutschrift(r)
        bestellung = str(r.get("OrderNumber") or "")
        if bestellung in aus:
            hinweise.append(f"Billbee-Beleg {r.get('InvoiceNumber')} zu {bestellung} ausgeschlossen (Doppelfakturierung)")
            continue
        land = str(r.get("ShippingCountry") or "DE").upper()
        gegen = k["erloese"] if land in EU else k["erloese_drittland"]
        leistung = next((_datum(r.get(f)) for f in ("ServiceDate", "DeliveryDate", "ShippedAt", "ShipDate",
                                                    "OrderDate") if r.get(f)), tag)
        extra = {"EU-Land und UStID (Bestimmung)": land, "Zusatzinformation - Art 1": "DistrCtryCode",
                 "Zusatzinformation- Inhalt 1": k.get("versandland", "DE"),
                 "Auftragsnummer": bestellung + ("-GS" if gs and bestellung else ""),
                 "Herkunft-Kz": "WK", "Festschreibung": "1",
                 "Leistungsdatum": leistung.strftime("%d%m%Y") if leistung else ""}
        out.append(Buchung(umsatz=betrag, soll_haben="H" if gs else "S", konto=k["debitor"], gegenkonto=gegen,
                           belegdatum=tag, belegfeld1=str(r.get("InvoiceNumber") or ""), buchungstext="",
                           bu_schluessel="", wkz="EUR", extra=extra))
    return out, hinweise
