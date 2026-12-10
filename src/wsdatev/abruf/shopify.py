"""Shopify Payments: Saldo-Transaktionen (Zahlung, Gebühr, Erstattung, Auszahlung).

Zugang: Windows-Anmeldeinformationsverwaltung, Dienst ``wsdatev-shopify``
(Benutzer = Shop-Adresse xxx.myshopify.com, Passwort = Admin-API-Token einer eigenen App mit
Leserecht „Shopify Payments Payouts“).

REST: GET /admin/api/{version}/shopify_payments/balance/transactions.json, neueste zuerst,
Blättern über den Link-Header (page_info). Felder: type, amount, fee, net, currency,
source_order_id, processed_at, payout_id, payout_status. Keine Kundendaten.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from .basis import Ablage, HttpSession, iso_z, monat_grenzen, pruefe

VERSION = "2025-10"


def _zeit(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _naechste(link: str | None) -> str | None:
    for teil in (link or "").split(","):
        m = re.search(r'<([^>]+)>;\s*rel="next"', teil)
        if m:
            return m.group(1)
    return None


def transaktionen(session: HttpSession, shop: str, token: str, start: datetime, ende: datetime) -> list[dict[str, Any]]:
    url: str | None = f"https://{shop}/admin/api/{VERSION}/shopify_payments/balance/transactions.json"
    params: dict[str, Any] | None = {"limit": 250}
    kopf = {"X-Shopify-Access-Token": token}
    alle: list[dict[str, Any]] = []
    while url:
        r = pruefe(session.get(url, headers=kopf, params=params, timeout=120), "Shopify-Transaktionen")
        params = None
        seite = r.json().get("transactions", [])
        alle.extend(t for t in seite if start <= _zeit(t["processed_at"]) < ende)
        if not seite or _zeit(seite[-1]["processed_at"]) < start:
            break
        url = _naechste(getattr(r, "headers", {}).get("Link"))
    return alle


def abrufen(session: HttpSession, shop: str, token: str, monat: str, ablage: Ablage) -> int:
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=1), ende + timedelta(days=1)
    daten = transaktionen(session, shop, token, start, ende)
    ablage.schreibe_json("transaktionen.json", daten, len(daten))
    ablage.abschliessen(quelle=f"Shopify Payments balance/transactions (API {VERSION})", von=iso_z(start), bis=iso_z(ende))
    return len(daten)
