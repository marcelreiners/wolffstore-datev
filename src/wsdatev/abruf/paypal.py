"""PayPal: Transaktionen über die Transaction Search API (REST).

Zugang: Windows-Anmeldeinformationsverwaltung, Dienst ``wsdatev-paypal``
(Benutzer = Client-ID, Passwort = Secret einer REST-App mit Berechtigung
„Transaction Search“).

Datensparsamkeit: abgerufen wird nur ``transaction_info`` (Betrag, Gebühr,
Status, Ereigniscode, Rechnungsnummer, Referenzen). Käuferdaten
(``payer_info``, ``shipping_info``) werden nicht angefordert.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from .basis import Ablage, HttpSession, iso_z, monat_grenzen, pruefe, zeitfenster

API = "https://api-m.paypal.com"
MAX_TAGE = 31          # Vorgabe der API je Abfrage
SEITE = 500            # größte erlaubte Seitengröße


def token(session: HttpSession, client_id: str, secret: str) -> str:
    r = pruefe(session.post(f"{API}/v1/oauth2/token", auth=(client_id, secret),
                            data={"grant_type": "client_credentials"}, timeout=60), "PayPal-Token")
    return r.json()["access_token"]


def transaktionen(session: HttpSession, tok: str, start, ende) -> list[dict[str, Any]]:
    """Alle Transaktionen eines Zeitraums, seitenweise, in 31-Tage-Fenstern."""
    alle: list[dict[str, Any]] = []
    for a, b in zeitfenster(start, ende, MAX_TAGE):
        seite, seiten = 1, 1
        while seite <= seiten:
            r = pruefe(session.get(
                f"{API}/v1/reporting/transactions",
                headers={"Authorization": f"Bearer {tok}"},
                params={"start_date": iso_z(a), "end_date": iso_z(b), "fields": "transaction_info",
                        "page_size": SEITE, "page": seite},
                timeout=120), f"PayPal-Transaktionen Seite {seite}")
            j = r.json()
            alle.extend(j.get("transaction_details", []))
            seiten = int(j.get("total_pages", 1) or 1)
            seite += 1
    return alle


VORLAUF_TAGE = 45      # frühere Zahlungen, damit Erstattungen ihre Rechnung finden
NACHLAUF_TAGE = 1      # Monat wird nach deutscher Zeit abgegrenzt, der Abruf nach UTC


def abrufen(session: HttpSession, client_id: str, secret: str, monat: str, ablage: Ablage) -> int:
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=VORLAUF_TAGE), ende + timedelta(days=NACHLAUF_TAGE)
    daten = transaktionen(session, token(session, client_id, secret), start, ende)
    ablage.schreibe_json("transaktionen.json", daten, len(daten))
    ablage.abschliessen(quelle="PayPal Transaction Search API", felder="transaction_info",
                        von=iso_z(start), bis=iso_z(ende))
    return len(daten)
