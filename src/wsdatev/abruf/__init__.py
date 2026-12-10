"""Datenabruf von Plattformen und Zahlungsanbietern.

Jeder Abrufer holt Rohdaten eines Zeitraums und legt sie unverändert lokal ab
(``exports/rohdaten/<anbieter>/<konto>/<JJJJ-MM>/``), zusammen mit einer
``manifest.json`` (Zeitpunkt, Zeitraum, Dateien, SHA-256, Anzahl Datensätze).
Die Buchungslogik liest später nur diese Rohdaten. So ist jeder Export
nachvollziehbar und lässt sich ohne erneuten Abruf wiederholen.

DSGVO: Rohdaten bleiben auf dem Rechner (``exports/`` ist in ``.gitignore``).
Wo die Schnittstelle es erlaubt, werden nur buchungsrelevante Felder abgerufen.
"""
