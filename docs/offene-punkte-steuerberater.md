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
