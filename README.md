# wolffstore-datev

Eigenbau als Ersatz für JTL2Datev (Jera). Liest Belege aus der JTL-Wawi-Datenbank (Wolffstore-Instanz)
und Zahlungsdaten der Marktplätze/Zahlungsanbieter und erzeugt DATEV-Buchungsstapel im EXTF-Format
für den Steuerberater.

Plan und Hintergrund: Claude Doc „JTL2Datev ersetzen: Analyse und Vorschlag Eigenbau“.

## Module

| Modul | Quelle | Status |
| --- | --- | --- |
| Verkaufsbelege (VK) | JTL-Datenbank | Grundgerüst |
| Amazon (MoreWolff, smartwash) | Settlements aus JTL (`export-amazon`), 09+10/2026 saldengleich mit JTL2Datev | Parallelbetrieb |
| eBay | eBay Finances API | geplant |
| OTTO | Kontoauszug (manuell) / API prüfen | geplant |
| Kaufland | Kaufland Seller API | geplant |
| Zalando | Zalando-Abrechnung | geplant |
| Shopify Payments | Shopify Admin API | geplant |
| Stripe | Stripe API (Balance Transactions) | geplant |
| PayPal | PayPal Transaction Search API | geplant |
| Mollie | Mollie Settlements API | geplant |
| Billbee (wolffstore_gmbh) | Billbee-Rechnungen + DATEV-Export aus Billbee, Amazon-Abrechnungen/Auszahlungen des Kontos wolffstore_gmbh | später (eigenes Modul) |

## Datenschutz (DSGVO)

- Läuft lokal auf dem Wolffstore-Rechner. Kundendaten verlassen das Haus nur als Export an den Steuerberater.
- Zugangsdaten (SQL, APIs) **nie** im Repository: nur in der Windows-Anmeldeinformationsverwaltung
  (über `keyring`) oder in einer lokalen `config/secrets.yaml`, die per `.gitignore` ausgeschlossen ist.
- SQL-Login nur mit Leserechten.
- Buchungstext ohne Kundennamen als Standard; Debitoren-Stammdaten nur bei Einzeldebitoren.
- Tests und Entwicklung nur mit pseudonymisierten Beispieldaten. Exporte (`exports/`) sind von Git ausgeschlossen.
- Das Vergleichsskript gibt Abweichungen ohne Buchungstext und ohne Namen aus.

## Nutzung (Entwurf)

```
python -m wsdatev compare ALT.csv NEU.csv          # zwei EXTF-Buchungsstapel vergleichen
python -m wsdatev export-vk --monat 2026-11        # Verkaufsbelege exportieren (in Arbeit)
```

## Aufbau

- `src/wsdatev/config.py`: Konfiguration laden (Konten, Module, Amazon-Konten)
- `src/wsdatev/extf.py`: DATEV-EXTF-Writer (Kopfzeile + Buchungszeilen)
- `src/wsdatev/compare.py`: Abgleich alter gegen neuer Export
- `config/config.example.yaml`: Beispielkonfiguration, als `config/config.yaml` kopieren
