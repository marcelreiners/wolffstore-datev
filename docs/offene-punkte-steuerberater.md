# Offene Punkte für den Abgleich mit dem Steuerberater

Bis zur Klärung übernimmt wsdatev immer das bisherige Verhalten von JTL2Datev. Die Punkte
werden am Ende gesammelt mit dem Steuerberater besprochen (Vorgabe Marcel, 10.12.2026).

| Nr. | Modul | Punkt | Bisheriges Verhalten (übernommen) |
| --- | --- | --- | --- |
| 1 | Zahlungsarten | JTL-Zahlungsart ID 1 heißt heute „Bar“ (B2B-Überweisungen aus dem Bankabgleich), in der alten Zuordnung „Datenexport“ | Debitor 20800 |
| 2 | Zahlungsarten | ID 9 heißt in JTL „GiroPay“, alte Zuordnung „Mollie“ | Debitor 20500 |
| 3 | Zahlungsarten | ID 12 heißt in JTL „manual“, alte Zuordnung „Parkplatz“ | Debitor 20200 |
| 4 | Zahlungsarten | 63 Zahlungsarten ohne Debitor | Debitor 20000 |
| 5 | PayPal | Transaktionen in Fremdwährung (USD-Umrechnungspaare) | nicht gebucht, nur als Warnung |
| 6 | PayPal | Zahlungen in zwei Teilen (1,00 + Rest) | wsdatev bucht beide Teile auf die Rechnung, JTL2Datev nur den größeren |
| 7 | Amazon | Auszahlung am Tag der letzten Position statt am Einzahlungstag | wie bisher (Marcel 10.12.) |
| 8 | Allgemein | Geldkonten je Zahlungsanbieter | wie bisher |
| 9 | VK | Buchungstext und Zusatzinfo 4 enthielten bisher den Kundennamen. Das Lese-Login für JTL darf die Namensspalten nicht lesen | vorerst leer; Freigabe/Recht nötig, falls gewünscht |
| 10 | VK | 5 Shop-Rechnungen ohne JTL-Zahlungsart (Text „Kredit-/Debitkarte“ o. ä.) gingen bisher auf 20001, eine Storno-Gutschrift auf 20300 | wsdatev: 20000 (Regel unklar) |
| 11 | VK | Debitor aus heutigem Kundenstamm: ein Kunde hat inzwischen eine Debitorennummer, bisher 20000 gebucht | wsdatev nimmt den heutigen Stand |
| 12 | VK | Leistungsdatum in JTL nachträglich geändert (58 Rechnungen in 10/2026 anders als im Alt-Export) | wsdatev nimmt den heutigen Stand |
| 13 | VK | Debitoren-Stammdaten (Stamm_DebKred) enthalten Personendaten (Adresse, Telefon, E-Mail) | noch nicht gebaut |
| 14 | Shop Apotheke | Zahlungsarten 72/73 „Klarna“ sind Shop-Apotheke-Bestellungen über Mirakl (Plattform 162), Geld kommt mit der Shop-Apotheke-Auszahlung. Alt (und neu) auf Debitor 20500 (= Mollie), während Shop-Apotheke-Zahlungsart 91 auf 20000 bucht; 2026 ca. 30–70 Zahlungen/Monat, 1–3 T€ | 20500 wie bisher |
| 15 | Zahlungsarten | Zahlungsart „1“ (ID 66) ist die Zahlungsart der Amazon-Bestellungen (passt zu 20001). Ausnahme: Henkel-Shop (Shop 25) nutzt 66 für Mollie-Zahlungen (1–3 Rechnungen/Monat), gebucht auf 20001 statt 20500 | Debitor 20001 |
| 16 | PayPal | Rund 13 Zahlungen/Monat mit anderer Belegnummer als JTL2Datev (JTL2Datev gleicht vermutlich Zahler-E-Mail ab; bewusst nicht nachgebaut, Marcel 10.12.) | Summen je Konto gleich |
| 17 | Zahlungsarten | GEKLÄRT (Marcel 11.12.): DocMorris, Shopapotheke, TikTok Shop bleiben ohne eigenen Debitor; ebenso „Verrechnung gegen Gutschrift“, „Go Cardless Gebühren“ | Debitor 20000 |
| 18 | Mollie | „Invoice Compensation“ (Cent-Beträge je Abrechnung) buchte JTL2Datev bis 04/2026 auf 1703 (03/2026 mit BU 94, 04/2026 ohne), seit 05/2026 auf 5912 BU 94 | 5912 BU 94 |
| 19 | eBay | Storno einer Erstattung (eBay-Typ CREDIT, 6× in 10/2026): JTL2Datev bucht Debitor S brutto UND die Gebühr ebenfalls S (5902 BU 9); das Geldkonto 1869 erhält dadurch mehr als eBay tatsächlich gutschreibt (z. B. 62,50 statt 55,48) | wie bisher nachgebaut |
| 20 | eBay | JTL2Datev bestimmt Datum und Monat der eBay-Transaktionen in US-Pazifikzeit (Transaktionen in den ersten Stunden des 1. landen im Vormonat) | wie bisher nachgebaut |
| 21 | Zalando | JTL2Datev hat Zalando nur für 08/2025 gebucht (Konto 1876, Debitor 20550, Gebühren 5912 BU 401, keine Auszahlungszeilen); Umsätze liefen 01/2025–02/2026 (z. B. 12/2025 ca. 21,6 T€). Wo wurden Zalando-Gebühren und -Auszahlungen der übrigen Monate gebucht? Seit 02/2026 keine Zalando-Verkäufe | nicht gebaut |
| 22 | Shop Apotheke / DocMorris | Kein eigener Zahlungs-/Abrechnungsstapel in JTL2Datev (2026: Shop Apotheke/Mirakl ca. 86 T€, DocMorris ca. 19 T€). Rechnungen laufen im VK-Stapel auf die Debitoren der Endkunden-Zahlungsart (PayPal 20300, Klarna 20500, Rechnung/DocMorris 20000). Wie werden die Marktplatz-Auszahlungen samt Provisionen gebucht (vermutlich direkt über Bank)? | wie bisher |
| 23 | Billbee (Amazon wolffstore_gmbh) | Billbee-Export bucht alle Belege auf 4400 ohne BU, auch Österreich (08–11/2026: 660 Rechnungen, 24,3 T€) und übrige EU-Länder; nur Drittland (GB) auf 4120. OSS nur über Ländercode in Spalte „EU-Land“. Ist das so gewollt? Kein 7-%-Konto | wie bisher |
| 24 | Billbee / VK | Doppelfakturierung 2026 (Rechnungen zu wolffstore_gmbh-Bestellungen aus JTL und Billbee): 313 Billbee-Duplikate am 20./21.08. storniert, 697 JTL-Belege zur Stornierung gemeldet (Liste JTL_Belegliste_fuer_Steuerberatung.csv). Sind die JTL-Stornos erfolgt bzw. vom StB berücksichtigt? | prüfen |
| 25 | Billbee (Amazon wolffstore_gmbh) | 519 Gutschriften 07–11/2026 (ohne ursprüngliche Billbee-Rechnung, meist Amazon-Erstattungen) bekommen neu das Rechnungsdatum als Leistungsdatum. Alt stand dort ein früheres Datum (vermutlich Amazon-Bestelldatum), das die Billbee-API nicht liefert. Beträge und Konten identisch | Rechnungsdatum |
