"""Amazon-Abrechnungen (Settlements) aus JTL in DATEV-Buchungen umsetzen.

Quelle: ``dbo.pf_amazon_settlement`` (Kopf) und ``dbo.pf_amazon_settlementpos`` (Positionen)
der WS-Datenbank, für die an JTL angebundenen Amazon-Konten. Eingelesen wird eine CSV
mit den Positionen (siehe ``POS_SPALTEN``) und eine mit den Köpfen (``KOPF_SPALTEN``);
so läuft die Umsetzung auch ohne Datenbankverbindung und ist testbar.

Buchungsschema wie bisher JTL2Datev (geprüft am Amazon-Stapel 10/2026):
- Geldkonto je Marktplatz (Amazon.de 1871 …) ist immer ``Konto``.
- Umsatz einer Bestellung (ItemPrice, Promotion) -> Gegenkonto Debitor 20001,
  Belegfeld 1 = Amazon-Bestellnummer, je Bestellung und Tag zusammengefasst.
- Gebühren -> Gebührenkonto laut Kontierung, mit BU-Schlüssel für § 13b (401).
- Auszahlung einer Abrechnung -> Geldtransit (1463) am Einzahlungsdatum.
- Unbekannte Positionsarten werden nicht geraten, sondern als Fehler gemeldet.
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from wsdatev.extf import Buchung

POS_SPALTEN = ["settlement_id", "kuser", "transaction_type", "order_id", "marketplace",
               "amount_type", "amount_description", "amount", "posted_date"]
KOPF_SPALTEN = ["settlement_id", "kuser", "deposit_date", "total_amount", "currency"]

DEBITOR = "debitor"
TRANSIT = "CASHTRANSITLEDGER"   # Verrechnung zwischen Amazon-Konten/Marktplätzen

# (amount_type, amount_description) -> Schlüssel der Kontierung oder DEBITOR.
# "*" passt auf jede Beschreibung. Reihenfolge: genaue Treffer vor "*".
REGELN: dict[tuple[str, str], str] = {
    ("ItemPrice", "*"): DEBITOR,
    ("Promotion", "*"): DEBITOR,
    ("ItemWithheldTax", "*"): "TAX_MARKETPLACEFACILITATOR",
    ("ItemFees", "Commission"): "FEE_ORDER_COMMISSION",
    ("ItemFees", "RefundCommission"): "FEE_REFUND_COMMISSION",
    ("ItemFees", "VariableClosingFee"): "FEE_ORDER_COMMISSION",
    ("ItemFees", "FixedClosingFee"): "FEE_ORDER_COMMISSION",
    ("ItemFees", "ShippingChargeback"): "FEE_ORDER_SHIPPING",
    ("ItemFees", "ShippingHB"): "FEE_ORDER_SHIPPING",
    ("ItemFees", "GiftwrapChargeback"): "FEE_ORDER_GIFTWRAPCHARGEBACK",
    ("ItemFees", "FBAPerUnitFulfillmentFee"): "FEE_FBA_PERUNIT",
    ("ItemFees", "FBAPerOrderFulfillmentFee"): "FEE_FBA_PERORDER",
    ("ItemFees", "FBAWeightBasedFee"): "FEE_FBA_WEIGHTBASED",
    ("ItemFees", "DigitalServicesFee"): "FEE_DIGITAL_SERVICE",
    ("ItemFees", "DigitalServicesFeeFBA"): "FEE_DIGITAL_SERVICE",
    ("ItemFees", "SalesTaxCollectionFee"): "FEE_ORDER_SALESTAXSERVICE",
    ("ItemFees", "*"): "FEE_OTHER_VARIOUS",
    ("other-transaction", "Storage Fee"): "FEE_FBA_OTHERS_STORAGE",
    ("other-transaction", "StorageRenewalBilling"): "FEE_FBA_OTHERS_STORAGE",
    ("other-transaction", "FBA Long-Term Storage Fee"): "FEE_FBA_OTHERS_STORAGE",
    ("other-transaction", "Subscription Fee"): "FEE_OTHER_ABO",
    ("other-transaction", "FBAInboundTransportationFee"): "FEE_FBA_OTHERS_TRANSPORT",
    ("other-transaction", "InboundTransportationFee"): "FEE_FBA_OTHERS_TRANSPORT",
    ("other-transaction", "Previous Reserve Amount Balance"): "RESERVEAMOUNTBALANCE",
    ("other-transaction", "Current Reserve Amount"): "RESERVEAMOUNTBALANCE",
    ("other-transaction", "RemovalComplete"): "FEE_FBA_RETURN_REMOVALCOMPLETE",
    ("other-transaction", "DisposalComplete"): "FEE_FBA_RETURN_REMOVALCOMPLETE",
    ("other-transaction", "Vine Enrollment Fee"): "FEE_VINE",
    ("FBA Inventory Reimbursement", "*"): "FEE_REIMBURSAL_LOSTS",
    ("other-transaction", "Shipping label purchase for return"): "SHIPPINGSERVICEOWN",
    ("other-transaction", "Payable to Amazon"): "CORRECTION",
    ("other-transaction", "Successful charge"): "CORRECTION",
    # Neuere Berichtsform: Transaktionstyp + Betragsart (gefunden im Probelauf 10/2026)
    ("AmazonFees", "Vine Enrollment Fee"): "FEE_VINE",
    ("AmazonFees", "*"): "FEE_OTHER_VARIOUS",
    ("FBAFees", "FBA Inventory Storage Fee"): "FEE_FBA_OTHERS_STORAGE",
    ("FBAFees", "*"): "FEE_FBA_OTHERS",
    ("Debt Adjustment", "*"): "CORRECTION",   # JTL2Datev 10/2026: 1370
    ("Transfers", "*"): "CORRECTION",
}

# Gebührenkonten bekommen bei aktivem § 13b den BU-Schlüssel; Erstattungen und
# Verrechnungskonten nicht.
OHNE_BU = {TRANSIT, "FEE_ECO_CONTRIBUTION", "FEE_REIMBURSAL_LOSTS", "FEE_REIMBURSAL_INSURANCEBENEFIT", "RESERVEAMOUNTBALANCE",
           "TAX_MARKETPLACEFACILITATOR", "CORRECTION", "CORRECTION_VAT", "TAX_ARTICLE"}


@dataclass
class Befund:
    art: str            # "fehler" | "warnung"
    text: str
    betrag: Decimal = Decimal(0)


def _datum(s: str) -> date:
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y"):
        try:
            return datetime.strptime(s[:19], fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Datum nicht lesbar: {s!r}")


def _betrag(s: str) -> Decimal:
    s = s.strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return Decimal(s)


def _ist_verrechnung(p: dict[str, str]) -> bool:
    """Verrechnungszeilen zählen nicht für den Marktplatz einer Abrechnung (wie JTL2Datev)."""
    tt = p.get("transaction_type", "")
    return (tt in ("Debt Adjustment", "Transfers")
            or p.get("amount_description") in ("Payable to Amazon", "Successful charge")
            or p.get("amount_type") in ("Payable to Amazon", "Successful charge"))


def regel(transaction_type: str, amount_type: str, beschreibung: str) -> str | None:
    """Erst Betragsart + Beschreibung, dann Transaktionstyp + Betragsart, jeweils genau vor "*"."""
    if "EPR" in amount_type or "Eco-contribution" in amount_type:
        return "FEE_ECO_CONTRIBUTION"   # Herstellerverantwortung (z. B. FR): JTL2Datev ohne BU
    for k in ((amount_type, beschreibung), (amount_type, "*"),
              (transaction_type, amount_type), (transaction_type, beschreibung), (transaction_type, "*")):
        if k in REGELN:
            return REGELN[k]
    return None


def marktplatz_eintrag(kontierung: list[dict[str, Any]], marktplatz: str) -> dict[str, Any] | None:
    m = (marktplatz or "").strip().lower()
    for e in kontierung:
        if str(e.get("TYP", "")).lower() == m:
            return e
    return None


def lese_csv(pfad: Path, spalten: list[str]) -> list[dict[str, str]]:
    with pfad.open(encoding="utf-8-sig", newline="") as fh:
        probe = fh.read(2048)
        fh.seek(0)
        trenner = ";" if probe.count(";") >= probe.count(",") else ","
        zeilen = list(csv.DictReader(fh, delimiter=trenner))
    fehlt = [s for s in spalten if zeilen and s not in zeilen[0]]
    if fehlt:
        raise KeyError(f"{pfad.name}: Spalten fehlen {fehlt}")
    return zeilen


def baue_buchungen(
    positionen: Iterable[dict[str, str]],
    koepfe: Iterable[dict[str, str]],
    kontierung: list[dict[str, Any]],
    von: date,
    bis: date,
    debitor: str = "20001",
    auszahlung_nach: str = "letzte_position",
) -> tuple[list[Buchung], list[Befund]]:
    """Positionen mit Buchungsdatum in [von, bis] und Auszahlungen in [von, bis] buchen.

    ``auszahlung_nach``: "letzte_position" (wie JTL2Datev: Tag der spätesten Position der
    Abrechnung) oder "einzahlung" (Einzahlungsdatum laut Abrechnungskopf).

    Wichtig: Bei "letzte_position" müssen ``positionen`` ALLE Positionen jeder Abrechnung
    enthalten, deren Auszahlung in Frage kommt, nicht nur die des Monats; sonst wird der
    Tag der letzten Position zu früh angenommen.
    """
    befunde: list[Befund] = []
    summen: dict[tuple, Decimal] = defaultdict(Decimal)
    positionen = list(positionen)

    # Je Abrechnung: häufigster Marktplatz (für Positionen ohne Marktplatz und die Auszahlung)
    # und das späteste Buchungsdatum (JTL2Datev bucht die Auszahlung an diesem Tag).
    zaehler: dict[str, Counter] = defaultdict(Counter)
    letzte_pos: dict[str, date] = {}
    for p in positionen:
        sid = p["settlement_id"]
        if p.get("marketplace") and not _ist_verrechnung(p):
            zaehler[sid][p["marketplace"]] += 1
        t = _datum(p["posted_date"])
        letzte_pos[sid] = max(letzte_pos.get(sid, t), t)
    marktplatz_je_settlement = {sid: c.most_common(1)[0][0] for sid, c in zaehler.items()}

    for p in positionen:
        tag = _datum(p["posted_date"])
        mp = p.get("marketplace", "") or marktplatz_je_settlement.get(p["settlement_id"], "")
        if not (von <= tag <= bis):
            continue
        betrag = _betrag(p["amount"])
        if betrag == 0:
            continue
        eintrag = marktplatz_eintrag(kontierung, mp)
        if eintrag is None:
            befunde.append(Befund("fehler", f"Kein Geldkonto für Marktplatz {mp!r}", betrag))
            continue
        schluessel = regel(p["transaction_type"], p["amount_type"], p["amount_description"])
        if schluessel is None:
            befunde.append(Befund("fehler", f"Unbekannte Position {p['transaction_type']}/"
                                  f"{p['amount_type']}/{p['amount_description']}", betrag))
            continue
        if schluessel == DEBITOR:
            gegen, bu, beleg = debitor, "", p.get("order_id", "")
        else:
            gegen = str(eintrag.get(schluessel) or "")
            if not gegen or gegen == "0":
                befunde.append(Befund("fehler", f"Kein Konto für {schluessel} ({mp})", betrag))
                continue
            bu = str(eintrag.get("TAXSTKEY_AEU") or "") if eintrag.get("TAX13B") and schluessel not in OHNE_BU else ""
            beleg = p.get("order_id", "") or p["settlement_id"]
        art = "R" if p["transaction_type"].lower().startswith("refund") else ""
        if schluessel != DEBITOR:
            art += "+" if betrag > 0 else "-"   # Soll und Haben getrennt, wie JTL2Datev
        summen[(tag, str(eintrag["LEDGER"]), gegen, bu, beleg, art)] += betrag

    for k in koepfe:
        if auszahlung_nach == "letzte_position":
            if k["settlement_id"] not in letzte_pos:
                befunde.append(Befund("warnung", f"Auszahlung {k['settlement_id']} ohne Positionen"))
                continue
            tag = letzte_pos[k["settlement_id"]]
        else:
            tag = _datum(k["deposit_date"])
        if not (von <= tag <= bis):
            continue
        mp = marktplatz_je_settlement.get(k["settlement_id"], "Amazon.de")
        eintrag = marktplatz_eintrag(kontierung, mp)
        if eintrag is None or not eintrag.get("DOCASHTRANSIT"):
            befunde.append(Befund("warnung", f"Auszahlung {k['settlement_id']} ohne Geldtransitkonto"))
            continue
        summen[(tag, str(eintrag["LEDGER"]), str(eintrag["CASHTRANSITLEDGER"]), "", k["settlement_id"], "A")] -= \
            _betrag(k["total_amount"])

    buchungen = [
        Buchung(umsatz=abs(v), soll_haben="S" if v > 0 else "H", konto=konto, gegenkonto=gegen,
                belegdatum=tag, belegfeld1=beleg[:36], bu_schluessel=bu, buchungstext="Amazon")
        for (tag, konto, gegen, bu, beleg, _art), v in sorted(summen.items(), key=lambda kv: kv[0])
        if v != 0
    ]
    return buchungen, befunde
