"""eBay (Sell Finances API) als Buchungen über das eBay-Geldkonto (1869), nachgebaut nach dem
JTL2Datev-Stapel „EBayPay_wolffstore_gmbh“ 10/2026:
- SALE: Bruttobetrag -> Debitor S; Gebühren der Bestellung eigene Zeile Gebührenkonto H, BU 9.
- REFUND (und DISPUTE): Betrag -> Debitor H; zurückerstattete Gebühren Gebührenkonto S, BU 9.
- Belegfeld 1: JTL-Rechnung zur eBay-Bestellnummer (bei Erstattung: Gutschrift gleichen Betrags, sonst die
  Rechnung), sonst die eBay-Bestellnummer. Zahlungs- und Gebührenzeile tragen denselben Beleg.
- Gebühren ohne Bestellung (NON_SALE_CHARGE, SHIPPING_LABEL …): je Tag verdichtet „Gebuehr kumuliert TT.MM.JJJJ“.
- TRANSFER: Gebührenkonto ohne BU, „interner Transfer (Gebühren)“.
- Auszahlung (payouts): Bankkonto H, Belegfeld 1 = Payout-ID, „Auszahlung“.
Datum: transactionDate bzw. payoutDate in deutscher Zeit. Erste Fassung ohne Live-Daten: wird beim Abgleich
gegen den alten Stapel nachgeschärft.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from wsdatev.extf import Buchung

BERLIN = ZoneInfo("Europe/Berlin")
KUNDE = {"SALE", "REFUND", "DISPUTE"}


@dataclass
class Befund:
    art: str
    text: str
    betrag: Decimal = Decimal(0)


def _tag(s: str) -> date:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(BERLIN).date()


def _w(b: Any) -> Decimal:
    if isinstance(b, dict):
        return Decimal(str(b.get("value") or "0"))
    return Decimal(str(b or "0"))


def _vorzeichen(t: dict[str, Any]) -> int:
    return 1 if (t.get("bookingEntry") or "CREDIT").upper() == "CREDIT" else -1


def baue_buchungen(transaktionen: Iterable[dict[str, Any]], auszahlungen: Iterable[dict[str, Any]],
                   belege: Iterable[dict[str, str]], konten: dict[str, Any], von: date, bis: date
                   ) -> tuple[list[Buchung], list[Befund]]:
    k = {a: str(b) for a, b in konten.items()}
    gebuehren_bu = k.get("gebuehren_bu", "9")
    re_je_auftrag: dict[str, dict[str, str]] = {}
    gs_je_rechnung: dict[str, list[dict[str, str]]] = defaultdict(list)
    for b in belege:
        if b.get("art") == "GS":
            gs_je_rechnung[b.get("rechnung", "")].append(b)
        elif b.get("ext_auftrag"):
            re_je_auftrag.setdefault(b["ext_auftrag"].strip(), b)
    buchungen: list[Buchung] = []
    befunde: list[Befund] = []

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str, bu: str = "") -> None:
        if betrag:
            buchungen.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H", konto=k["geldkonto"],
                                     gegenkonto=gegen, belegdatum=tag, belegfeld1=beleg[:36], buchungstext=text[:60],
                                     bu_schluessel=bu, wkz=""))

    kumuliert: dict[date, Decimal] = defaultdict(Decimal)
    for t in sorted(transaktionen, key=lambda x: (x.get("transactionDate") or "", x.get("transactionId") or "")):
        if not t.get("transactionDate"):
            continue
        tag = _tag(t["transactionDate"])
        if not (von <= tag <= bis):
            continue
        betrag = _w(t.get("amount"))
        if ((t.get("amount") or {}).get("currency") or "EUR") != "EUR":
            befunde.append(Befund("warnung", f"eBay-Transaktion {t.get('transactionId')} nicht in EUR", betrag))
            continue
        typ = (t.get("transactionType") or "").upper()
        v = _vorzeichen(t)
        gebuehr = _w(t.get("totalFeeAmount"))
        if typ in KUNDE:
            auftrag = (t.get("orderId") or "").strip()
            re = re_je_auftrag.get(auftrag)
            brutto = _w(t.get("totalFeeBasisAmount")) or (betrag + gebuehr if v > 0 else betrag)
            if re is None:
                beleg = auftrag or t.get("transactionId", "")
            elif v < 0:
                offen = gs_je_rechnung.get(re.get("rechnung", ""), [])
                g = next((x for x in offen if abs(_w(x.get("betrag"))) == betrag), None)
                if g is not None:
                    offen.remove(g)
                beleg = (g or re).get("belegnr", "")
            else:
                beleg = re.get("belegnr", "")
            if v > 0:
                buche(brutto, k["debitor"], tag, beleg, f"{auftrag} eBay")
                buche(-gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebühr", gebuehren_bu)
            else:
                buche(-betrag, k["debitor"], tag, beleg, f"{auftrag} eBay Erstattung")
                buche(gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebührenerstattung", gebuehren_bu)
        elif typ == "TRANSFER":
            buche(v * betrag, k["gebuehren"], tag, "", "interner Transfer (Gebühren)")
        elif typ in ("NON_SALE_CHARGE", "SHIPPING_LABEL", "ADJUSTMENT", "CREDIT"):
            kumuliert[tag] += v * betrag
        elif typ in ("WITHDRAWAL", "PAYOUT"):
            continue  # kommt über die Auszahlungsliste
        else:
            befunde.append(Befund("warnung", f"eBay-Typ {typ} ({t.get('transactionId')}) nicht gebucht", v * betrag))
    for tag, summe in sorted(kumuliert.items()):
        buche(summe, k["gebuehren"], tag, "", f"Gebuehr kumuliert {tag:%d.%m.%Y}", gebuehren_bu)
    for p in auszahlungen:
        if not p.get("payoutDate") or (p.get("payoutStatus") or "SUCCEEDED") in ("FAILED", "REVERSED"):
            continue
        tag = _tag(p["payoutDate"])
        if von <= tag <= bis:
            buche(-_w(p.get("amount")), k["bank"], tag, str(p.get("payoutId", "")), "Auszahlung")
    return buchungen, befunde
