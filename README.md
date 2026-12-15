# wolffstore-datev

Eigenbau als Ersatz für JTL2Datev (Jera). Liest Belege aus der JTL-Wawi-Datenbank (Wolffstore-Instanz)
und Zahlungsdaten der Marktplätze/Zahlungsanbieter und erzeugt DATEV-Buchungsstapel im EXTF-Format
für den Steuerberater.

Plan und Hintergrund: Claude Doc „JTL2Datev ersetzen: Analyse und Vorschlag Eigenbau“.

## Module

| Modul | Quelle | Status |
| --- | --- | --- |
| Verkaufsbelege (VK) | JTL-Datenbank (`export-vk --teil 1/2`) | Parallelbetrieb: 10/2026 abgeglichen (Teil 2 identisch, Teil 1 bis auf 2× 0,01 € und 2 Debitoren) |
| Amazon (MoreWolff, smartwash) | Settlements aus JTL (`export-amazon`) | Parallelbetrieb: 09+10/2026 saldengleich |
| PayPal | PayPal Transaction Search API (`abruf paypal`, `export-paypal`) | Parallelbetrieb: 10/2026 je Gegenkonto gleich |
| OTTO | Kontoauszug-CSV aus dem Partnerportal (`export-otto`) | Parallelbetrieb: 10/2026 summengleich |
| Kaufland | Seller API, Buchungsreport (`abruf kaufland`) | vorbereitet; Konto derzeit gesperrt |
| Mollie | Mollie API (`abruf mollie`, `export-mollie`) | fertig; 03/04/06/10 2026 abgeglichen (Rest: 1703-Cent-Beträge bis 04/2026) |
| Shopify Payments | Shopify Admin API (`abruf shopify`, `export-shopify`) | gebaut; Zugang über Thomas (Connector-App darf nicht genutzt werden), kein Auto-Abruf |
| eBay | Sell Finances API mit Signatur (`ebay-anmelden`, `ebay-signaturschluessel`, `abruf ebay`, `export-ebay`) | fertig; 01–10/2026 abgeglichen, 5902-Saldo centgenau |
| Zalando | `zalando_buchung` (nach Stapel 08/2025) | vorbereitet; seit 02/2026 nicht genutzt |
| Stripe | – | 2026 kaum Umsätze (3 Zahlungen Shop 80) |
| Billbee (wolffstore_gmbh) | Billbee API orders/invoices + orders (`abruf billbee`, `export-billbee`) | fertig; 07–11/2026 mit altem Billbee-Export abgeglichen, centgenau (Leistungsdatum: siehe offene Punkte Nr. 25) |

Offene Konten-/Zuordnungsfragen für den Steuerberater: `docs/offene-punkte-steuerberater.md`.

## Datenschutz (DSGVO)

- Läuft lokal auf dem Wolffstore-Rechner. Kundendaten verlassen das Haus nur als Export an den Steuerberater.
- Zugangsdaten (SQL, APIs) **nie** im Repository: nur in der Windows-Anmeldeinformationsverwaltung
  (über `keyring`) oder in einer lokalen `config/secrets.yaml`, die per `.gitignore` ausgeschlossen ist.
- SQL-Login nur mit Leserechten.
- Buchungstext ohne Kundennamen als Standard; Debitoren-Stammdaten nur bei Einzeldebitoren.
- Tests und Entwicklung nur mit pseudonymisierten Beispieldaten. Exporte (`exports/`) sind von Git ausgeschlossen.
- Das Vergleichsskript gibt Abweichungen ohne Buchungstext und ohne Namen aus.

## Nutzung

Auf dem WS-PC im Ordner des Repos (venv aktiv):

```
git pull
pip install -e .                       # nach Änderungen an pyproject.toml

# Teil 1 (nach dem 20.): Verkaufsbelege 01.–20.
python -m wsdatev monat --monat 2026-11 --teil 1

# Teil 2 (nach Monatsende): Verkaufsbelege 21.–Ende, Amazon, PayPal, OTTO
python -m wsdatev monat --monat 2026-11 --teil 2 --otto-datei "C:\…\Kontoauszug_2026-11-01_2026-11-30.csv"
```

Ergebnis: `exports\2026-11\EXTF_*.csv` und `protokoll.txt` (Anzahl Buchungen, Fehler, Warnungen je
Modul). Ein Fehler in einem Modul hält die anderen nicht auf; das Protokoll nennt ihn.
Die EXTF-Dateien gehen wie bisher an den Steuerberater.

Einstellungen pflegen (Zahlungsarten → Debitor mit Positivliste, Erlöskonten, Konten der Anbieter,
Export starten): `python -m wsdatev einstellungen` öffnet eine Seite im Browser, nur auf diesem PC
(127.0.0.1:8765). Änderungen landen in `config/einstellungen.yaml` und überlagern die aus JTL2Datev
übernommene `config/kontierung_jtl2datev.yaml`, die unverändert bleibt. Ist dort eine Positivliste
gespeichert, meldet der VK-Export jede Zahlungsart ohne Debitor, die nicht freigegeben ist.

Einzelne Module: `export-vk`, `export-amazon`, `abruf paypal` + `export-paypal`, `export-otto`.
Abgleich mit JTL2Datev: `python -m wsdatev compare <alt.csv> <neu.csv> --bericht abgleich.csv`.

Zugänge liegen in der Windows-Anmeldeinformationsverwaltung (`wsdatev-paypal`, später
`wsdatev-kaufland`, `wsdatev-mollie`, `wsdatev-shopify-lesen`), die JTL-Datenbank wird nur lesend über
`C:\Sammelordner_Team\_tools\jtl_query.ps1 -Ziel WS` angesprochen.

## Aufbau

- `src/wsdatev/config.py`: Konfiguration laden (Konten, Module, Amazon-Konten)
- `src/wsdatev/extf.py`: DATEV-EXTF-Writer (Kopfzeile + Buchungszeilen)
- `src/wsdatev/compare.py`: Abgleich alter gegen neuer Export
- `config/config.example.yaml`: Beispielkonfiguration, als `config/config.yaml` kopieren
