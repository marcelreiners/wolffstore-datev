"""Mollie: Saldo-Bewegungen (Balances API) eines Zeitraums.

Zugang: Windows-Anmeldeinformationsverwaltung, Dienst ``wsdatev-mollie`` (Passwort = Live-API-Key
``live_…``). Abgerufen werden die Bewegungen des Hauptsaldos (Zahlungen, Erstattungen,
Rückbuchungen, Gebühren, Auszahlungen). Kundendaten fragen wir nicht an; die Bewegungen
enthalten nur Beträge, Typ, Zeit und Bezug (z. B. Zahlungs-ID).

Die API liefert die Bewegungen neueste zuerst; wir blättern, bis wir vor dem Zeitraum sind.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .basis import Ablage, HttpSession, iso_z, monat_grenzen, pruefe

API = "https://api.mollie.com/v2"
SEITE = 250
VORLAUF_TAGE = 1
NACHLAUF_TAGE = 1


def _zeit(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def bewegungen(session: HttpSession, key: str, start: datetime, ende: datetime) -> list[dict[str, Any]]:
    kopf = {"Authorization": f"Bearer {key}"}
    url: str | None = f"{API}/balances/primary/transactions"
    params: dict[str, Any] | None = {"limit": SEITE}
    alle: list[dict[str, Any]] = []
    while url:
        j = pruefe(session.get(url, headers=kopf, params=params, timeout=120), "Mollie-Bewegungen").json()
        params = None   # der next-Link enthält die Parameter schon
        seite = (j.get("_embedded") or {}).get("balance_transactions", [])
        for t in seite:
            z = _zeit(t["createdAt"])
            if start <= z < ende:
                alle.append(t)
        if not seite or _zeit(seite[-1]["createdAt"]) < start:
            break
        url = ((j.get("_links") or {}).get("next") or {}).get("href")
    return alle


def abrufen(session: HttpSession, key: str, monat: str, ablage: Ablage) -> int:
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=VORLAUF_TAGE), ende + timedelta(days=NACHLAUF_TAGE)
    daten = bewegungen(session, key, start, ende)
    ablage.schreibe_json("bewegungen.json", daten, len(daten))
    ablage.abschliessen(quelle="Mollie Balances API (primary)", von=iso_z(start), bis=iso_z(ende))
    return len(daten)
