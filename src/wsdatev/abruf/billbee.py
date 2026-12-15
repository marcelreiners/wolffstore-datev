"""Billbee: Rechnungen und Gutschriften eines Monats (für das Amazon-Konto wolffstore_gmbh).

Zugang: Windows-Anmeldeinformationsverwaltung
- ``wsdatev-billbee-key``: Passwort = API-Key (von support@billbee.io)
- ``wsdatev-billbee``: Benutzer = Billbee-Benutzername, Passwort = API-Passwort (Billbee → Einstellungen → API)

Endpunkt GET /api/v1/orders/invoices (Seiten à 250, höchstens 2 Anfragen/Sekunde). Abgelegt werden nur
Belegdaten ohne Personenbezug: Nummer, Datum, Beträge, Steuer, Land, Shop/Plattform, Bestellnummer.
"""

from __future__ import annotations

import time
from datetime import timedelta
from typing import Any

from .basis import Ablage, HttpSession, monat_grenzen, pruefe

API = "https://app.billbee.io/api/v1"
SEITE = 250
# Tatsächliche Felder der API (geprüft 15.12.2026). Personenbezogene Felder (Name, Firma, E-Mail,
# Kunden-/Debitornummer, USt-ID des Kunden) werden bewusst nicht abgelegt.
FELDER = ("BillbeeId", "InvoiceNumber", "Type", "InvoiceDate", "TotalGross", "TotalNet", "Currency", "OrderNumber",
          "ShopName", "ShippingCountry", "VatMode", "VatFlags", "PayDate", "PaymentTypeId", "MerchantVatId")
POS_FELDER = ("Position", "Amount", "TotalGrossValue", "TotalNetValue", "TotalVatAmount", "VatRate", "Sku")


def _reduziere(r: dict[str, Any]) -> dict[str, Any]:
    out = {f: r.get(f) for f in FELDER if f in r}
    out["Positions"] = [{f: p.get(f) for f in POS_FELDER if f in p} for p in (r.get("Positions") or [])]
    return out


def rechnungen(session: HttpSession, api_key: str, user: str, passwort: str, von: str, bis: str,
               pause: float = 0.6) -> list[dict[str, Any]]:
    kopf = {"X-Billbee-Api-Key": api_key, "Accept": "application/json"}
    alle: list[dict[str, Any]] = []
    seite = 1
    while True:
        r = pruefe(session.get(f"{API}/orders/invoices", headers=kopf, auth=(user, passwort), timeout=120,
                               params={"minInvoiceDate": von, "maxInvoiceDate": bis, "page": seite,
                                       "pageSize": SEITE, "includePositions": "true"}), "Billbee-Rechnungen").json()
        daten = r.get("Data") or []
        alle.extend(_reduziere(x) for x in daten)
        gesamt = int((r.get("Paging") or {}).get("TotalPages") or 1)
        if not daten or seite >= gesamt:
            return alle
        seite += 1
        time.sleep(pause)


AUFTRAG_FELDER = ("BillBeeOrderId", "OrderNumber", "InvoiceNumber", "InvoiceDate", "ShippedAt", "CreatedAt")
RUECKBLICK_TAGE = 120  # Gutschriften können sich auf ältere Aufträge beziehen


def auftraege(session: HttpSession, api_key: str, user: str, passwort: str, von: str, bis: str,
              pause: float = 0.6) -> list[dict[str, Any]]:
    """Aufträge (nur Nummern und Versanddatum) für das Leistungsdatum; ohne Adressen/Namen."""
    kopf = {"X-Billbee-Api-Key": api_key, "Accept": "application/json"}
    alle: list[dict[str, Any]] = []
    seite = 1
    while True:
        r = pruefe(session.get(f"{API}/orders", headers=kopf, auth=(user, passwort), timeout=120,
                               params={"minOrderDate": von, "maxOrderDate": bis, "page": seite, "pageSize": SEITE}),
                   "Billbee-Aufträge").json()
        daten = r.get("Data") or []
        alle.extend({f: x.get(f) for f in AUFTRAG_FELDER} for x in daten)
        gesamt = int((r.get("Paging") or {}).get("TotalPages") or 1)
        if not daten or seite >= gesamt:
            return alle
        seite += 1
        time.sleep(pause)


def abrufen(session: HttpSession, api_key: str, user: str, passwort: str, monat: str, ablage: Ablage,
            pause: float = 0.6) -> int:
    start, ende = monat_grenzen(monat)
    # maxInvoiceDate ist exklusiv (Belege vom Monatsletzten fehlten sonst) -> bis zum Ersten des Folgemonats
    # abrufen; baue_buchungen filtert anschließend auf den Monat.
    daten = rechnungen(session, api_key, user, passwort, start.date().isoformat(), ende.date().isoformat(), pause)
    ablage.schreibe_json("rechnungen.json", daten, len(daten))
    auf = auftraege(session, api_key, user, passwort, (start - timedelta(days=RUECKBLICK_TAGE)).date().isoformat(),
                    ende.date().isoformat(), pause)
    ablage.schreibe_json("auftraege.json", auf, len(auf))
    ablage.abschliessen(quelle="Billbee API orders/invoices + orders", von=start.date().isoformat(),
                        bis=(ende - timedelta(days=1)).date().isoformat())
    return len(daten)
