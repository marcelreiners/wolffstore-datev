"""Shopify Payments: Saldo-Transaktionen als Buchungen über das Shopify-Geldkonto.

Es gibt keinen alten JTL2Datev-Stapel (Shopify wurde nie exportiert). Aufgebaut wie Mollie/PayPal und mit
den alten Shopify-Einstellungen (Geldkonto, Gebührenkonto 5910 mit BU 94, Debitor 20600):
- charge: Betrag -> Debitor S; Gebühr eigene Zeile Gebührenkonto H (BU).
- refund / dispute: Betrag -> Debitor H; Belegfeld 1 = JTL-Gutschrift der Rechnung (gleicher Betrag, sonst
  die erste offene), sonst Rechnungsnummer; Gebühr wie oben.
- payout (und payout_failure/_cancellation): Betrag -> Bank-/Transitkonto, Belegfeld 1 = Payout-ID.
- übrige Typen (adjustment, reserve, application_fee …): Netto -> Korrekturkonto, mit Hinweis.
Rechnung: über die Transaktions-ID (tZahlung 'shopify:<id>'), sonst über den Bestellnamen (SW…).
Debitor: Kunden-Debitor, sonst der der Zahlungsart, sonst der Shopify-Debitor. Datum processed_at, deutsche Zeit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from wsdatev.extf import Buchung

BERLIN = ZoneInfo("Europe/Berlin")
AUSZAHLUNG = {"payout", "payout_failure", "payout_cancellation"}
KUNDE = {"charge", "refund", "dispute", "chargeback", "dispute_reversal", "chargeback_reversal"}


@dataclass
class Befund:
    art: str
    text: str
    betrag: Decimal = Decimal(0)


def _tag(s: str) -> date:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(BERLIN).date()


def _d(x: Any) -> Decimal:
    return Decimal(str(x or "0"))


CSV_TYP = {"charge": "charge", "refund": "refund", "payout": "payout", "adjustment": "adjustment",
           "chargeback": "dispute", "dispute": "dispute", "chargeback won": "dispute_reversal",
           "reserve": "reserve", "application fee refund": "adjustment"}


def lese_auszahlungs_csv(pfad) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Shopify-Admin-Export „Finanzen → Auszahlungen → Transaktionen exportieren“ (CSV) in das Format der
    Balance Transactions umwandeln. Spalten (englisch): Transaction Date, Type, Order, Payout Status, Payout Date,
    Payout ID, Amount, Fee, Net, Currency. Gibt Transaktionen und Bestellnamen (Pseudo-ID -> Name) zurück."""
    import csv

    trans: list[dict[str, Any]] = []
    namen: dict[str, str] = {}
    with open(pfad, encoding="utf-8-sig", newline="") as fh:
        for i, z in enumerate(csv.DictReader(fh)):
            z = {(k or "").strip().lower(): (v or "").strip() for k, v in z.items()}
            typ = CSV_TYP.get(z.get("type", "").lower(), z.get("type", "").lower())
            zeit = z.get("transaction date", "")
            zeit = zeit.replace(" ", "T", 1) if "T" not in zeit else zeit
            zeit = zeit.replace(" ", "")  # "2026-10-05T10:00:00 +0200" -> "...+0200"
            if zeit[-5:-4] in "+-" and zeit[-3] != ":":
                zeit = zeit[:-2] + ":" + zeit[-2:]
            bestellung = z.get("order", "").lstrip("#")
            sid = f"csv{i}" if bestellung else ""
            if bestellung:
                namen[sid] = bestellung
            trans.append({"id": f"csv{i}", "type": typ, "amount": z.get("amount") or "0", "fee": z.get("fee") or "0",
                          "net": z.get("net") or "0", "currency": z.get("currency") or "EUR", "processed_at": zeit,
                          "payout_id": z.get("payout id", ""), "payout_status": z.get("payout status", ""),
                          "source_order_id": sid})
    return trans, namen


def baue_buchungen(transaktionen: Iterable[dict[str, Any]], bestellnamen: dict[str, str],
                   belege: Iterable[dict[str, str]], konten: dict[str, Any], debitor_je_zahlungsart: dict[str, str],
                   von: date, bis: date) -> tuple[list[Buchung], list[Befund]]:
    k = {a: str(b) for a, b in konten.items()}
    re_tx: dict[str, dict[str, str]] = {}
    re_auftrag: dict[str, dict[str, str]] = {}
    gs_je_rechnung: dict[str, list[dict[str, str]]] = {}
    for b in belege:
        if b.get("art") == "GS":
            gs_je_rechnung.setdefault(b.get("rechnung", ""), []).append(b)
            continue
        if b.get("transaktion_id"):
            re_tx[b["transaktion_id"].strip()] = b
        if b.get("ext_auftrag"):
            re_auftrag.setdefault(b["ext_auftrag"].strip(), b)
    buchungen: list[Buchung] = []
    befunde: list[Befund] = []

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str, bu: str = "") -> None:
        if betrag:
            buchungen.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H", konto=k["geldkonto"],
                                     gegenkonto=gegen, belegdatum=tag, belegfeld1=beleg[:36], buchungstext=text,
                                     bu_schluessel=bu, wkz=""))

    def debitor(b: dict[str, str] | None) -> str:
        if b is None:
            return k["debitor"]
        kd = (b.get("kunden_debitor") or "").strip()
        if kd not in ("", "0"):
            return kd
        return debitor_je_zahlungsart.get((b.get("zahlungsart") or "").strip()) or k["debitor"]

    for t in sorted(transaktionen, key=lambda x: (x.get("processed_at") or "", str(x.get("id")))):
        if t.get("test") or not t.get("processed_at"):
            continue
        tag = _tag(t["processed_at"])
        if not (von <= tag <= bis):
            continue
        if (t.get("currency") or "EUR").upper() != "EUR":
            befunde.append(Befund("warnung", f"Shopify-Transaktion {t.get('id')} nicht in EUR", _d(t.get("amount"))))
            continue
        typ = (t.get("type") or "").lower()
        betrag, gebuehr = _d(t.get("amount")), _d(t.get("fee"))
        if typ in AUSZAHLUNG:
            buche(betrag, k["bank"], tag, str(t.get("payout_id") or t.get("source_id") or t.get("id")), "Auszahlung")
            continue
        if typ not in KUNDE:
            befunde.append(Befund("hinweis", f"Shopify-Transaktion {t.get('id')} Typ {typ} auf Korrekturkonto",
                                  _d(t.get("net"))))
            buche(_d(t.get("net")), k["korrektur"], tag, str(t.get("id")), f"Shopify {typ}")
            continue
        tx = str(t.get("source_order_transaction_id") or "")
        name = bestellnamen.get(str(t.get("source_order_id") or ""), "")
        re = re_tx.get(tx) or re_auftrag.get(name)
        if re is None:
            befunde.append(Befund("warnung", f"Shopify {typ} {name or tx or t.get('id')} ohne JTL-Rechnung", betrag))
            beleg = name or tx or str(t.get("id"))
        elif betrag < 0:
            offen = gs_je_rechnung.get(re.get("rechnung", ""), [])
            g = next((x for x in offen if abs(_d(x.get("betrag"))) == abs(betrag)), offen[0] if offen else None)
            if g is not None:
                offen.remove(g)
                beleg = g.get("belegnr", "")
            else:
                befunde.append(Befund("hinweis", f"Shopify {typ} zu {re.get('belegnr')} ohne JTL-Gutschrift", betrag))
                beleg = re.get("belegnr", "")
        else:
            beleg = re.get("belegnr", "")
        buche(betrag, debitor(re), tag, beleg, f"{beleg} Shopify")
        buche(-gebuehr, k["gebuehren"], tag, beleg, "Shopify Gebühr", k.get("gebuehren_bu", ""))
    return buchungen, befunde
