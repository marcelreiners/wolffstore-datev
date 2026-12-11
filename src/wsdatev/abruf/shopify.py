"""Shopify Payments: Saldo-Transaktionen (Zahlung, Gebühr, Erstattung, Auszahlung).

Zugang: eigene App im Shopify Dev Dashboard (seit 01.01.2026 der Weg für eigene Shops), Scope
``read_shopify_payments_payouts``, im Shop installiert. Windows-Anmeldeinformationsverwaltung,
Dienst ``wsdatev-shopify-lesen`` (eigene Lese-App, NICHT die Connector-App): Benutzer = Client-ID, Passwort = Client-Secret. Die Shop-Adresse
(xxx.myshopify.com) kommt über ``--shop``. Das Zugriffstoken holen wir bei jedem Lauf per
Client-Credentials-Grant (gilt 24 h) und speichern es nicht.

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


def bestellnamen(session: HttpSession, shop: str, token: str, ids: list[int]) -> dict[str, str]:
    """Bestell-ID -> Bestellname ohne '#' (nur diese zwei Felder, Scope read_orders)."""
    out: dict[str, str] = {}
    kopf = {"X-Shopify-Access-Token": token}
    for i in range(0, len(ids), 250):
        teil = ids[i:i + 250]
        r = session.get(f"https://{shop}/admin/api/{VERSION}/orders.json", headers=kopf, timeout=120,
                        params={"ids": ",".join(str(x) for x in teil), "status": "any", "fields": "id,name",
                                "limit": 250})
        if getattr(r, "status_code", 200) == 403:
            return out  # read_orders fehlt: Zuordnung dann nur über die Transaktions-ID
        for o in pruefe(r, "Shopify-Bestellungen").json().get("orders", []):
            out[str(o["id"])] = str(o.get("name", "")).lstrip("#")
    return out


SCOPES = "read_shopify_payments_payouts,read_shopify_payments_accounts"
REDIRECT = "https://localhost/wsdatev/callback"


def anmelde_url(shop: str, client_id: str, state: str) -> str:
    from urllib.parse import urlencode

    return f"https://{shop}/admin/oauth/authorize?" + urlencode(
        {"client_id": client_id, "scope": SCOPES, "redirect_uri": REDIRECT, "state": state})


def pruefe_rueckleitung(url: str, secret: str, state: str, shop: str) -> str:
    """Zurückgeleitete Adresse prüfen (state, shop, HMAC) und den Code zurückgeben."""
    import hashlib
    import hmac
    from urllib.parse import parse_qsl, urlparse

    teile = dict(parse_qsl(urlparse(url.strip()).query, keep_blank_values=True))
    if teile.get("state") != state:
        raise ValueError("state passt nicht – bitte die Anmeldung neu starten")
    if teile.get("shop") != shop:
        raise ValueError(f"falscher Shop: {teile.get('shop')}")
    mac = teile.pop("hmac", "")
    nachricht = "&".join(f"{k}={v}" for k, v in sorted(teile.items()))
    if not hmac.compare_digest(hmac.new(secret.encode(), nachricht.encode(), hashlib.sha256).hexdigest(), mac):
        raise ValueError("HMAC ungültig")
    return teile["code"]


def code_tauschen(session: HttpSession, shop: str, client_id: str, secret: str, code: str) -> dict[str, Any]:
    r = pruefe(session.post(f"https://{shop}/admin/oauth/access_token",
                            data={"client_id": client_id, "client_secret": secret, "code": code}, timeout=60),
               "Shopify-Anmeldung")
    return r.json()


def zugriffstoken(session: HttpSession, shop: str, client_id: str, secret: str) -> str:
    r = pruefe(session.post(f"https://{shop}/admin/oauth/access_token",
                            data={"grant_type": "client_credentials", "client_id": client_id,
                                  "client_secret": secret}, timeout=60), "Shopify-Token")
    return r.json()["access_token"]


def abrufen(session: HttpSession, shop: str, client_id: str, secret: str, monat: str, ablage: Ablage,
            token: str | None = None) -> int:
    """Mit gespeichertem Zugriffstoken (Kunden-Shop, per shopify-anmelden) oder per Client-Credentials."""
    token = token or zugriffstoken(session, shop, client_id, secret)
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=1), ende + timedelta(days=1)
    daten = transaktionen(session, shop, token, start, ende)
    ablage.schreibe_json("transaktionen.json", daten, len(daten))
    ids = sorted({int(t["source_order_id"]) for t in daten if t.get("source_order_id")})
    namen = bestellnamen(session, shop, token, ids) if ids else {}
    ablage.schreibe_json("bestellungen.json", namen, len(namen))
    ablage.abschliessen(quelle=f"Shopify Payments balance/transactions (API {VERSION})", von=iso_z(start), bis=iso_z(ende))
    return len(daten)
