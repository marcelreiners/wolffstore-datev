"""Mollie: Zahlungen und Abrechnungen (Settlements) eines Monats.

Zugang: Windows-Anmeldeinformationsverwaltung, Dienst ``wsdatev-mollie`` (Passwort = Live-API-Key).

Abgelegt werden
- ``zahlungen.json``: Zahlungen (nur id, Betrag, Status, Methode, Zeiten, Settlement, Erstattet/Rückbelastet),
  keine Kunden- oder Kartendaten;
- ``abrechnungen.json``: Settlements mit Referenz, Datum, Betrag und Perioden (Umsatz/Kosten);
- ``bewegungen.json``: Saldo-Bewegungen der Balances API (zur Kontrolle);
- ``erstattungen.json`` / ``rueckbelastungen.json``: Refunds und Chargebacks (id, Betrag, Zeit, Zahlung).
Die Listen kommen neueste zuerst; wir blättern, bis wir vor dem Zeitraum sind.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable

from .basis import Ablage, HttpSession, iso_z, monat_grenzen, pruefe

API = "https://api.mollie.com/v2"
SEITE = 250
VORLAUF_TAGE = 1
NACHLAUF_TAGE = 1
ZAHLUNG_FELDER = ("id", "amount", "status", "method", "createdAt", "paidAt", "settlementId", "settlementAmount",
                  "amountRefunded", "amountChargedBack", "mode")
RUECK_FELDER = ("id", "amount", "status", "createdAt", "paymentId", "settlementId", "settlementAmount")
ABRECHNUNG_FELDER = ("id", "reference", "settledAt", "createdAt", "status", "amount", "periods", "invoiceId")


def _zeit(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def _blaettern(session: HttpSession, key: str, pfad: str, eingebettet: str, start: datetime,
               zeitfeld: Callable[[dict], datetime | None]) -> list[dict[str, Any]]:
    kopf = {"Authorization": f"Bearer {key}"}
    url: str | None = f"{API}/{pfad}"
    params: dict[str, Any] | None = {"limit": SEITE}
    alle: list[dict[str, Any]] = []
    while url:
        j = pruefe(session.get(url, headers=kopf, params=params, timeout=120), f"Mollie {pfad}").json()
        params = None
        seite = (j.get("_embedded") or {}).get(eingebettet, [])
        alle.extend(seite)
        letzte = zeitfeld(seite[-1]) if seite else None
        if not seite or (letzte is not None and letzte < start):
            break
        url = ((j.get("_links") or {}).get("next") or {}).get("href")
    return alle


def bewegungen(session: HttpSession, key: str, start: datetime, ende: datetime) -> list[dict[str, Any]]:
    alle = _blaettern(session, key, "balances/primary/transactions", "balance_transactions", start,
                      lambda t: _zeit(t.get("createdAt")))
    return [t for t in alle if start <= _zeit(t["createdAt"]) < ende]


def zahlungen(session: HttpSession, key: str, start: datetime, ende: datetime) -> list[dict[str, Any]]:
    # Zahlungen werden nach Erstellung sortiert; bezahlt kann bis zu Tagen später sein -> 40 Tage Vorlauf
    alle = _blaettern(session, key, "payments", "payments", start - timedelta(days=40),
                      lambda t: _zeit(t.get("createdAt")))
    out = []
    for p in alle:
        bezahlt = _zeit(p.get("paidAt"))
        if bezahlt and start <= bezahlt < ende:
            out.append({f: p[f] for f in ZAHLUNG_FELDER if f in p})
    return out


def abrechnungen(session: HttpSession, key: str, start: datetime, ende: datetime) -> list[dict[str, Any]]:
    alle = _blaettern(session, key, "settlements", "settlements", start,
                      lambda t: _zeit(t.get("settledAt") or t.get("createdAt")))
    out = []
    for s in alle:
        z = _zeit(s.get("settledAt"))
        if z and start <= z < ende:
            out.append({f: s[f] for f in ABRECHNUNG_FELDER if f in s})
    return out


def rueckzahlungen(session: HttpSession, key: str, pfad: str, start: datetime,
                   ende: datetime) -> list[dict[str, Any]]:
    """Refunds (pfad 'refunds') oder Chargebacks (pfad 'chargebacks') mit createdAt im Zeitraum."""
    alle = _blaettern(session, key, pfad, pfad, start, lambda t: _zeit(t.get("createdAt")))
    return [{f: t[f] for f in RUECK_FELDER if f in t} for t in alle
            if t.get("createdAt") and start <= _zeit(t["createdAt"]) < ende]


def abrufen(session: HttpSession, key: str, monat: str, ablage: Ablage) -> int:
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=VORLAUF_TAGE), ende + timedelta(days=NACHLAUF_TAGE)
    za = zahlungen(session, key, start, ende)
    ab = abrechnungen(session, key, start, ende)
    bw = bewegungen(session, key, start, ende)
    ablage.schreibe_json("zahlungen.json", za, len(za))
    ablage.schreibe_json("abrechnungen.json", ab, len(ab))
    ablage.schreibe_json("bewegungen.json", bw, len(bw))
    er = rueckzahlungen(session, key, "refunds", start, ende)
    rb = rueckzahlungen(session, key, "chargebacks", start, ende)
    ablage.schreibe_json("erstattungen.json", er, len(er))
    ablage.schreibe_json("rueckbelastungen.json", rb, len(rb))
    ablage.abschliessen(quelle="Mollie API v2 (payments, settlements, refunds, chargebacks, balances/primary/transactions)",
                        von=iso_z(start), bis=iso_z(ende))
    return len(za)
