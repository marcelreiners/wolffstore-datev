"""Zalando (vorbereitet, aktuell nicht genutzt): Abrechnungszeilen als Buchungen über das Zalando-Konto (1876).

Nachgebaut nach dem einzigen JTL2Datev-Stapel 08/2025:
- Verkauf: Betrag -> Debitor S; Erstattung/Retoure: Debitor H.
- je Vorgang zwei Gebührenzeilen auf 5912 mit BU 401: „Zalando-Gebühr“ (Provision) und „Zahlungsgebühr“.
- Belegfeld 1: JTL-Rechnung bzw. Gutschrift zur Zalando-Bestellnummer, sonst die Bestellnummer.
- Auszahlungen gab es im alten Stapel nicht; hier optional (Bankkonto), sobald der Bericht sie enthält.

Eingang sind bereits vereinheitlichte Zeilen (dict): bestellnr, art ('verkauf' | 'erstattung' | 'auszahlung'),
betrag (positiv), provision, zahlungsgebuehr (positiv = Belastung), datum (JJJJ-MM-TT), referenz.
Den Zalando-Bericht (zDirect/Partner-Portal) bilden wir darauf ab, wenn Zalando wieder genutzt wird.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Iterable

from wsdatev.extf import Buchung


def _d(x: Any) -> Decimal:
    return Decimal(str(x or "0").replace(",", "."))


def baue_buchungen(zeilen: Iterable[dict[str, Any]], belege: dict[str, dict[str, str]], konten: dict[str, Any],
                   von: date, bis: date) -> list[Buchung]:
    k = {a: str(b) for a, b in konten.items()}
    out: list[Buchung] = []

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str, bu: str = "") -> None:
        if betrag:
            out.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H", konto=k["geldkonto"],
                               gegenkonto=gegen, belegdatum=tag, belegfeld1=beleg[:36], buchungstext=text[:60],
                               bu_schluessel=bu, wkz=""))

    for z in zeilen:
        tag = date.fromisoformat(z["datum"][:10])
        if not (von <= tag <= bis):
            continue
        art = (z.get("art") or "").lower()
        nr = str(z.get("bestellnr") or "")
        if art == "auszahlung":
            buche(-_d(z.get("betrag")), k["bank"], tag, str(z.get("referenz") or ""), "Auszahlung")
            continue
        b = belege.get(nr, {})
        beleg = (b.get("gs") if art == "erstattung" else b.get("re")) or b.get("re") or nr
        vz = 1 if art == "verkauf" else -1
        buche(vz * _d(z.get("betrag")), k["debitor"], tag, beleg, f"{nr} Zalando")
        buche(-_d(z.get("provision")), k["gebuehren"], tag, beleg, f"{nr} Zalando-Gebühr", k.get("gebuehren_bu", ""))
        buche(-_d(z.get("zahlungsgebuehr")), k.get("zahlungsgebuehren", k["gebuehren"]), tag, beleg,
              f"{nr} Zahlungsgebühr", k.get("gebuehren_bu", ""))
    return out
