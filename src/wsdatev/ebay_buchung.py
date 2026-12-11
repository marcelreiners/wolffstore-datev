"""eBay (Sell Finances API) als Buchungen über das eBay-Geldkonto (1869), nachgebaut nach dem
JTL2Datev-Stapel „EBayPay_wolffstore_gmbh“ 10/2026:
- SALE: Bruttobetrag (totalFeeBasisAmount) -> Debitor S; Gebühren eigene Zeile Gebührenkonto H, BU 9.
- REFUND (und DISPUTE): Brutto -> Debitor H; zurückerstattete Gebühren Gebührenkonto S, BU 9.
- CREDIT (Storno einer Erstattung): Brutto -> Debitor S, Gebühr ebenfalls S (so JTL2Datev).
- Belegfeld 1: JTL-Rechnung zur eBay-Bestellnummer (gültige vor stornierter), ohne Rechnung die JTL-Auftragsnummer,
  sonst die eBay-Bestellnummer; bei Erstattung die Gutschrift der Rechnung (gleicher Betrag, sonst die erste), bei
  stornierter Rechnung deren Storno-Gutschrift.
- Gebühren ohne Bestellung (NON_SALE_CHARGE, SHIPPING_LABEL): je Tag verdichtet „Gebuehr kumuliert TT.MM.JJJJ“,
  saldiert über alle feeTypes je (UTC-Tag, Pazifik-Tag), Offsite-Gebühren je Pazifik-Tag; außer der Monatsrechnung (Memo INVOICE… oder Zeitraum): eigene Zeile.
- ADJUSTMENT: Gebührenkonto ohne BU, „interner Transfer (Gebühren)“.
- TRANSFER (Bankeinzug aufs Guthaben): Bankkonto, „Bankeinzug“, Belegfeld 1 = payoutId der Transaktion.
- DISPUTE: Einbehaltkonto (1371) „Einbehalt“; CREDIT mit Referenz CASE_ID oder PAYMENTS_DISPUTE_ID:
  1371 „Einbehalt Rückbuchung“.
- Auszahlung (payouts): Bankkonto H, Belegfeld 1 = Payout-ID, „Auszahlung“.
Datum: transactionDate in US-Pazifikzeit (wie JTL2Datev, auch für die Monatszugehörigkeit), payoutDate in
deutscher Zeit. Abgeglichen mit 01–10/2026.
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
PAZIFIK = ZoneInfo("America/Los_Angeles")  # JTL2Datev rechnet eBay-Transaktionen in US-Pazifikzeit
KUNDE = {"SALE", "REFUND", "DISPUTE", "CREDIT"}


@dataclass
class Befund:
    art: str
    text: str
    betrag: Decimal = Decimal(0)


def _tag(s: str, zone: ZoneInfo = BERLIN) -> date:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(zone).date()


def _w(b: Any) -> Decimal:
    if isinstance(b, dict):
        return Decimal(str(b.get("value") or "0"))
    return Decimal(str(b or "0"))


def _monatsrechnung(t: dict[str, Any]) -> bool:
    """eBay-Monatsrechnung: OTHER_FEES ohne Referenzen, Memo „INVOICE-…“ oder Zeitraum „JJJJ-MM-TT - JJJJ-MM-TT“."""
    import re

    memo = (t.get("transactionMemo") or "").strip()
    if memo.upper().startswith("INVOICE"):
        return True
    return ((t.get("feeType") or "").upper() == "OTHER_FEES" and not t.get("references")
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}\s*-\s*\d{4}-\d{2}-\d{2}", memo) is not None)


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
            # Vorrang: gültige Rechnung > stornierte Rechnung > Auftrag (AU)
            def rang(x: dict[str, str]) -> int:
                return 0 if x.get("art") == "AU" else (1 if x.get("storniert") == "1" else 2)
            alt = re_je_auftrag.get(b["ext_auftrag"].strip())
            if alt is None or rang(b) > rang(alt):
                re_je_auftrag[b["ext_auftrag"].strip()] = b
    buchungen: list[Buchung] = []
    befunde: list[Befund] = []

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str, bu: str = "") -> None:
        if betrag:
            buchungen.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H", konto=k["geldkonto"],
                                     gegenkonto=gegen, belegdatum=tag, belegfeld1=beleg[:36], buchungstext=text[:60],
                                     bu_schluessel=bu, wkz=""))

    kumuliert: dict[tuple[date, date], Decimal] = defaultdict(Decimal)
    for t in sorted(transaktionen, key=lambda x: (x.get("transactionDate") or "", x.get("transactionId") or "")):
        if not t.get("transactionDate"):
            continue
        tag = _tag(t["transactionDate"], PAZIFIK)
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
            brutto = _w(t.get("totalFeeBasisAmount")) or (betrag + gebuehr if v > 0 else betrag - gebuehr)
            if re is None:
                beleg = auftrag or t.get("transactionId", "")
            elif typ == "REFUND" and re.get("storniert") == "1" and re.get("storno_gs"):
                beleg = re["storno_gs"]  # stornierte Rechnung ohne Ersatz: Erstattung auf die Storno-Gutschrift
            elif typ == "REFUND" and re.get("rechnung"):
                offen = gs_je_rechnung.get(re.get("rechnung", ""), [])
                g = next((x for x in offen if abs(_w(x.get("betrag"))) == brutto), offen[0] if offen else None)
                if g is not None:
                    offen.remove(g)
                beleg = (g or re).get("belegnr", "")
            else:
                beleg = re.get("belegnr", "")
            fall = any((r.get("referenceType") or "").upper() in ("CASE_ID", "PAYMENTS_DISPUTE_ID")
                       for r in t.get("references") or [])
            if typ == "DISPUTE":
                # Einbehalt bei Zahlungsstreit (so JTL2Datev): Einbehaltkonto, ohne BU
                buche(v * betrag, k["einbehalt"], tag, beleg, "Einbehalt")
                buche(-gebuehr if v > 0 else gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebühr", gebuehren_bu)
            elif typ == "CREDIT" and fall:
                buche(v * betrag, k["einbehalt"], tag, beleg, "Einbehalt Rückbuchung")
                buche(gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebühr", gebuehren_bu)
            elif typ == "SALE":
                buche(brutto, k["debitor"], tag, beleg, f"{auftrag} eBay")
                buche(-gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebühr", gebuehren_bu)
            elif typ == "CREDIT":
                # wie JTL2Datev: Storno einer Erstattung -> Debitor S brutto und Gebühr ebenfalls S
                buche(brutto, k["debitor"], tag, beleg, f"{auftrag} eBay Gutschrift")
                buche(gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebühr", gebuehren_bu)
            else:
                buche(-brutto, k["debitor"], tag, beleg, f"{auftrag} eBay Erstattung")
                buche(gebuehr, k["gebuehren"], tag, beleg, f"{auftrag} eBay Gebührenerstattung", gebuehren_bu)
        elif typ == "TRANSFER":
            # Bankeinzug auf das eBay-Guthaben (so JTL2Datev): Bankkonto, Belegfeld = zugehörige Auszahlung
            buche(v * betrag, k["bank"], tag, str(t.get("payoutId") or ""), "Bankeinzug")
        elif typ == "ADJUSTMENT":
            buche(v * betrag, k["gebuehren"], tag, "", "interner Transfer (Gebühren)")
        elif typ == "NON_SALE_CHARGE" and _monatsrechnung(t):
            buche(v * betrag, k["gebuehren"], tag, "", t.get("transactionMemo") or "eBay Rechnung", gebuehren_bu)
        elif typ in ("NON_SALE_CHARGE", "SHIPPING_LABEL"):
            # JTL2Datev saldiert Gebühren ohne Bestellung je (UTC-Tag, Pazifik-Tag); „Promoted Offsite fee“
            # (OTHER_FEES) nach Pazifik-Tag. Exakt lässt sich die alte Gruppierung nicht nachbauen (Monatssaldo gleich).
            utc_tag = _tag(t["transactionDate"], ZoneInfo("UTC"))
            if (t.get("feeType") or "").upper() == "OTHER_FEES":
                utc_tag = tag
            kumuliert[(utc_tag, tag)] += v * betrag
        elif typ in ("WITHDRAWAL", "PAYOUT"):
            continue  # kommt über die Auszahlungsliste
        else:
            befunde.append(Befund("warnung", f"eBay-Typ {typ} ({t.get('transactionId')}) nicht gebucht", v * betrag))
    for (_, tag), summe in sorted(kumuliert.items(), key=lambda x: (x[0][1], x[0][0])):
        buche(summe, k["gebuehren"], tag, "", f"Gebuehr kumuliert {tag:%d.%m.%Y}", gebuehren_bu)
    for p in auszahlungen:
        if not p.get("payoutDate") or (p.get("payoutStatus") or "SUCCEEDED") in ("FAILED", "REVERSED"):
            continue
        tag = _tag(p["payoutDate"])
        if von <= tag <= bis:
            buche(-_w(p.get("amount")), k["bank"], tag, str(p.get("payoutId", "")), "Auszahlung")
    return buchungen, befunde
