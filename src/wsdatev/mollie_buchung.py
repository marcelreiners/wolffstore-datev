"""Mollie: Zahlungen und Abrechnungen als Buchungen über das Mollie-Geldkonto (1868).

Nachgebaut nach dem JTL2Datev-Stapel 10/2026:
- Zahlung (Datum paidAt, deutsche Zeit) -> Debitor S, Belegfeld 1 = JTL-Rechnungsnummer über die
  Mollie-ID (tr_…) in tZahlung; Debitor = Kunden-Debitor, sonst der der Zahlungsart, sonst Standard.
- Je Abrechnung (Datum settledAt): Kosten „Invoice Compensation“ als eigene Zeile, übrige Kosten
  zusammengefasst als „Withheld transaction fees“ (5912, BU 94); Auszahlung -> 1465, Belegfeld 1 =
  Settlement-Referenz mit '-' statt '.'.
- Erstattung/Rückbelastung (Datum createdAt, deutsche Zeit) -> Debitor H; Belegfeld 1 = JTL-Gutschrift
  (zuerst über die Mollie-ID der Rechnungszahlung, sonst gleicher Betrag am selben Tag), sonst die Mollie-ID.
  Debitor nach der Rechnung der Gutschrift, sonst Standard. Die negative Umsatzzeile im Settlement wird
  nicht gebucht (sie ist in der Auszahlung verrechnet).
Nicht nachgebaut: bis 04/2026 buchte JTL2Datev „Invoice Compensation“ auf 1703; seit 05/2026 wie hier 5912.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from wsdatev.extf import Buchung

BERLIN = ZoneInfo("Europe/Berlin")
KOMPENSATION = "invoice compensation"


@dataclass
class Befund:
    art: str
    text: str
    betrag: Decimal = Decimal(0)


def _tag(s: str) -> date:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(BERLIN).date()


def _wert(b: Any) -> Decimal:
    return Decimal(str((b or {}).get("value", "0") if isinstance(b, dict) else b or "0"))


def _rund(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _kosten(abrechnung: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for jahr in (abrechnung.get("periods") or {}).values():
        for periode in jahr.values():
            out.extend(periode.get("costs") or [])
    return out


def baue_buchungen(zahlungen: Iterable[dict[str, Any]], abrechnungen: Iterable[dict[str, Any]],
                   belege: Iterable[dict[str, str]], konten: dict[str, Any], debitor_je_zahlungsart: dict[str, str],
                   standard_debitor: str, von: date, bis: date,
                   erstattungen: Iterable[dict[str, Any]] = (), gutschriften: Iterable[dict[str, str]] = ()
                   ) -> tuple[list[Buchung], list[Befund]]:
    k = {a: str(b) for a, b in konten.items()}
    nach_tx = {b["transaktion_id"].strip(): b for b in belege if b.get("transaktion_id")}
    buchungen: list[Buchung] = []
    befunde: list[Befund] = []

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str, bu: str = "") -> None:
        if betrag:
            buchungen.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H", konto=k["geldkonto"],
                                     gegenkonto=gegen, belegdatum=tag, belegfeld1=beleg[:36], buchungstext=text,
                                     bu_schluessel=bu, wkz=""))

    for z in zahlungen:
        if not z.get("paidAt"):
            continue
        tag = _tag(z["paidAt"])
        if not (von <= tag <= bis):
            continue
        betrag = _wert(z.get("amount"))
        if (z.get("amount") or {}).get("currency", "EUR") != "EUR":
            befunde.append(Befund("warnung", f"Mollie-Zahlung {z['id']} nicht in EUR", betrag))
            continue
        b = nach_tx.get(z["id"])
        if b is None:
            befunde.append(Befund("warnung", f"Mollie-Zahlung {z['id']} ohne JTL-Rechnung", betrag))
            debitor, beleg = k["debitor"], z["id"]
        else:
            kd = (b.get("kunden_debitor") or "").strip()
            debitor = kd if kd not in ("", "0") else (debitor_je_zahlungsart.get(b.get("zahlungsart", "").strip())
                                                      or standard_debitor)
            beleg = b.get("belegnr") or z["id"]
        buche(betrag, debitor, tag, beleg, f"{beleg} Mollie")

    def debitor_von(b: dict[str, str]) -> str:
        kd = (b.get("kunden_debitor") or "").strip()
        if kd not in ("", "0"):
            return kd
        return debitor_je_zahlungsart.get((b.get("zahlungsart") or "").strip()) or standard_debitor

    offen = list(gutschriften)
    for e in sorted(erstattungen, key=lambda x: x.get("createdAt") or ""):
        if not e.get("createdAt") or (e.get("status") in ("failed", "canceled")):
            continue
        tag = _tag(e["createdAt"])
        if not (von <= tag <= bis):
            continue
        betrag = abs(_wert(e.get("amount")))
        pid = e.get("paymentId") or ""
        treffer = [g for g in offen if pid and (g.get("transaktion_id") or "").strip() == pid
                   and abs(Decimal(g.get("betrag") or "0")) == betrag]
        if not treffer:
            treffer = [g for g in offen if abs(Decimal(g.get("betrag") or "0")) == betrag
                       and (g.get("datum") or "")[:10] == tag.isoformat()]
        if len(treffer) > 1:
            befunde.append(Befund("hinweis", f"Mollie-Erstattung {e.get('id')}: {len(treffer)} passende "
                                  "Gutschriften, erste genommen", betrag))
        if treffer:
            g = treffer[0]
            offen.remove(g)
            debitor, beleg = debitor_von(g), g.get("gutschrift") or e.get("id", "")
        else:
            befunde.append(Befund("warnung", f"Mollie-Erstattung {e.get('id')} ohne JTL-Gutschrift", betrag))
            debitor, beleg = standard_debitor, e.get("id", "")
        buche(-betrag, debitor, tag, beleg, f"{beleg} Mollie Erstattung")

    for a in abrechnungen:
        if not a.get("settledAt"):
            continue
        tag = _tag(a["settledAt"])
        if not (von <= tag <= bis):
            continue
        kompensation, gebuehren = Decimal(0), Decimal(0)
        for c in _kosten(a):
            brutto = _wert(c.get("amountGross"))
            if KOMPENSATION in (c.get("description") or "").lower():
                kompensation += brutto
            else:
                gebuehren += brutto
        bu = k.get("gebuehren_bu", "")
        buche(-_rund(kompensation), k["gebuehren"], tag, "", "Invoice Compensation", bu)
        buche(-_rund(gebuehren), k["gebuehren"], tag, "", "Withheld transaction fees", bu)
        buche(-_wert(a.get("amount")), k["bank"], tag, (a.get("reference") or "").replace(".", "-"), "Auszahlung")
    return buchungen, befunde
