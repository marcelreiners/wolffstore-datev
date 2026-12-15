"""Kommandozeile: ``python -m wsdatev <befehl>``."""

from __future__ import annotations

import argparse
from typing import Any
from pathlib import Path

from wsdatev.compare import schreibe_bericht, vergleiche
from wsdatev.einstellungen import lade_kontierung


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="wsdatev", description="JTL-Wawi -> DATEV EXTF (Wolffstore)")
    sub = p.add_subparsers(dest="befehl", required=True)

    c = sub.add_parser("compare", help="Zwei EXTF-Buchungsstapel vergleichen (alt gegen neu)")
    c.add_argument("alt", type=Path)
    c.add_argument("neu", type=Path)
    c.add_argument("--bericht", type=Path, default=Path("abgleich.csv"))

    e = sub.add_parser("export-vk", help="Verkaufsbelege (Rechnungen/Gutschriften) als EXTF-Stapel")
    e.add_argument("--monat", required=True, help="JJJJ-MM")
    e.add_argument("--teil", type=int, choices=[0, 1, 2], default=0,
                   help="1 = 01.-20., 2 = 21.-Monatsende, 0 = ganzer Monat")
    e.add_argument("--belege", type=Path, help="CSV der JTL-Belege (ohne: direkt aus JTL holen)")
    e.add_argument("--jtl-skript", type=Path, default=None, help="Pfad zu jtl_query.ps1")
    e.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    e.add_argument("--ziel", type=Path, default=None)

    a = sub.add_parser("abruf", help="Rohdaten eines Anbieters für einen Monat lokal abholen")
    a.add_argument("anbieter", choices=["paypal", "amazon", "mollie", "kaufland", "shopify", "ebay", "billbee"])
    a.add_argument("--monat", required=True, help="JJJJ-MM")
    a.add_argument("--konto", default="1", help="Amazon: Kontokennung (1-4)")
    a.add_argument("--ziel", type=Path, default=Path("exports"))
    a.add_argument("--shop", default=None, help="Shopify: Shop-Adresse xxx.myshopify.com")

    am = sub.add_parser("export-amazon", help="Amazon-Abrechnungen (CSV aus JTL) als EXTF-Stapel")
    am.add_argument("--monat", required=True, help="JJJJ-MM")
    am.add_argument("--positionen", type=Path, help="CSV der Positionen (ohne: direkt aus JTL holen)")
    am.add_argument("--koepfe", type=Path, help="CSV der Köpfe (ohne: direkt aus JTL holen)")
    am.add_argument("--kusers", default="3,14", help="JTL-Amazon-Konten (kUser), Standard 3,14")
    am.add_argument("--jtl-skript", type=Path, default=None, help="Pfad zu jtl_query.ps1")
    am.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    am.add_argument("--ziel", type=Path, default=None)

    pp = sub.add_parser("export-paypal", help="PayPal-Transaktionen (API-Abruf) als EXTF-Stapel")
    pp.add_argument("--monat", required=True, help="JJJJ-MM")
    pp.add_argument("--transaktionen", type=Path, help="transaktionen.json (Standard: aus exports/rohdaten)")
    pp.add_argument("--belege", type=Path, help="CSV der JTL-Belege (ohne: direkt aus JTL holen)")
    pp.add_argument("--jtl-skript", type=Path, default=None, help="Pfad zu jtl_query.ps1")
    pp.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    pp.add_argument("--ziel", type=Path, default=None)

    ot = sub.add_parser("export-otto", help="OTTO-Kontoauszug (CSV aus dem Partnerportal) als EXTF-Stapel")
    ot.add_argument("--monat", required=True, help="JJJJ-MM")
    ot.add_argument("--datei", type=Path, required=True, help="Kontoauszug_JJJJ-MM-01_JJJJ-MM-TT.csv")
    ot.add_argument("--gutschriften", type=Path, help="CSV der JTL-Gutschriften (ohne: direkt aus JTL holen)")
    ot.add_argument("--jtl-skript", type=Path, default=None)
    ot.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    ot.add_argument("--ziel", type=Path, default=None)

    mo = sub.add_parser("monat", help="Monatsexport: alle Module in einen Ordner, mit Protokoll")
    mo.add_argument("--monat", required=True, help="JJJJ-MM")
    mo.add_argument("--teil", type=int, choices=[0, 1, 2], default=0,
                    help="1 = VK 01.-20.; 2 = VK 21.-Ende + Zahlungsmodule des Monats; 0 = alles für den ganzen Monat")
    mo.add_argument("--otto-datei", type=Path, default=None, help="OTTO-Kontoauszug (CSV); ohne: OTTO auslassen")
    mo.add_argument("--ohne-abruf", action="store_true", help="vorhandene PayPal-Rohdaten nutzen")
    mo.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    mo.add_argument("--jtl-skript", type=Path, default=None)
    mo.add_argument("--ziel", type=Path, default=None, help="Ordner (Standard: exports/JJJJ-MM)")

    ui = sub.add_parser("einstellungen", help="Einstellungen im Browser pflegen (nur lokal)")
    ui.add_argument("--port", type=int, default=8765)
    ui.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    ui.add_argument("--nicht-oeffnen", action="store_true")

    mo2 = sub.add_parser("export-mollie", help="Mollie-Zahlungen und -Abrechnungen als EXTF-Stapel")
    mo2.add_argument("--monat", required=True, help="JJJJ-MM")
    mo2.add_argument("--belege", type=Path, help="CSV der JTL-Zahlungen mit tr_-ID (ohne: direkt aus JTL holen)")
    mo2.add_argument("--gutschriften", type=Path, help="CSV der JTL-Gutschriften (ohne: direkt aus JTL holen)")
    mo2.add_argument("--jtl-skript", type=Path, default=None)
    mo2.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    mo2.add_argument("--ziel", type=Path, default=None)

    ea = sub.add_parser("ebay-anmelden", help="eBay-Verkäuferkonto einmalig verbinden (legt wsdatev-ebay an)")
    ea.add_argument("--runame", default=None, help="RuName aus developer.ebay.com (User Tokens)")
    ea.add_argument("--konto", default="1")
    ea.add_argument("--benutzer", default="wolffstore_gmbh")

    sa = sub.add_parser("shopify-anmelden", help="eigene Shopify-Lese-App im Shop installieren (legt Zugang in den Tresor)")
    sa.add_argument("--shop", default=None)
    sa.add_argument("--nur-link", action="store_true",
                    help="nur den Installationslink erzeugen (state wird lokal gemerkt), z. B. für Thomas")
    sa.add_argument("--rueckleitung-datei", type=Path, default=None,
                    help="auf eine Datei mit der zurückgeleiteten Adresse warten, sie einlesen und danach löschen")
    sa.add_argument("--warten", type=int, default=120, help="Minuten, die auf die Datei gewartet wird")

    tr = sub.add_parser("tresor-eintragen", help="Zugangsdaten sicher in den Windows-Tresor legen (verdeckte Eingabe)")
    tr.add_argument("name", help="z. B. wsdatev-billbee-key")
    tr.add_argument("--benutzer", default=None)

    bbp = sub.add_parser("export-billbee", help="Billbee-Rechnungen/Gutschriften (wolffstore_gmbh) als EXTF-Stapel")
    bbp.add_argument("--monat", required=True, help="JJJJ-MM")
    bbp.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    bbp.add_argument("--ziel", type=Path, default=None)

    es = sub.add_parser("ebay-signaturschluessel",
                        help="eBay-Signaturschlüssel einmalig erzeugen (legt wsdatev-ebay-signatur an)")
    es.add_argument("--neu", action="store_true", help="auch erzeugen, wenn schon einer im Tresor liegt")

    eb = sub.add_parser("export-ebay", help="eBay-Transaktionen und -Auszahlungen als EXTF-Stapel")
    eb.add_argument("--monat", required=True, help="JJJJ-MM")
    eb.add_argument("--konto", default="1", help="eBay-Konto (1 = wolffstore_gmbh)")
    eb.add_argument("--belege", type=Path, help="CSV der JTL-Belege (ohne: direkt aus JTL holen)")
    eb.add_argument("--stand", default=None, help="Stichtag JJJJ-MM-TT: nur Rechnungen/Gutschriften, die an diesem "
                    "Tag schon existierten (für Nachläufe und Abgleich mit alten Stapeln); Standard heute")
    eb.add_argument("--jtl-skript", type=Path, default=None)
    eb.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    eb.add_argument("--ziel", type=Path, default=None)

    sh = sub.add_parser("export-shopify", help="Shopify-Payments-Transaktionen als EXTF-Stapel")
    sh.add_argument("--monat", required=True, help="JJJJ-MM")
    sh.add_argument("--belege", type=Path, help="CSV der JTL-Belege (ohne: direkt aus JTL holen)")
    sh.add_argument("--auszahlungs-csv", type=Path, default=None,
                    help="Shopify-Admin-Export Auszahlungen -> Transaktionen (statt API-Rohdaten)")
    sh.add_argument("--jtl-skript", type=Path, default=None)
    sh.add_argument("--kontierung", type=Path, default=Path("config/kontierung_jtl2datev.yaml"))
    sh.add_argument("--ziel", type=Path, default=None)

    args = p.parse_args(argv)
    if args.befehl == "export-amazon":
        return _export_amazon(args)
    if args.befehl == "einstellungen":
        from wsdatev import ui as oberflaeche

        oberflaeche.starten(args.port, args.kontierung, not args.nicht_oeffnen)
        return 0
    if args.befehl == "monat":
        return _monat_export(args)
    if args.befehl == "export-mollie":
        return _export_mollie(args)
    if args.befehl == "shopify-anmelden":
        return _shopify_anmelden(args)
    if args.befehl == "tresor-eintragen":
        return _tresor_eintragen(args)
    if args.befehl == "export-billbee":
        return _export_billbee(args)
    if args.befehl == "ebay-signaturschluessel":
        return _ebay_signaturschluessel(args)
    if args.befehl == "ebay-anmelden":
        return _ebay_anmelden(args)
    if args.befehl == "export-ebay":
        return _export_ebay(args)
    if args.befehl == "export-shopify":
        return _export_shopify(args)
    if args.befehl == "export-otto":
        return _export_otto(args)
    if args.befehl == "export-paypal":
        return _export_paypal(args)
    if args.befehl == "abruf":
        return _abruf(args)
    if args.befehl == "compare":
        diffs = vergleiche(args.alt, args.neu)
        schreibe_bericht(diffs, args.bericht)
        print(f"{len(diffs)} Abweichungen. Bericht: {args.bericht}")
        return 1 if diffs else 0
    if args.befehl == "export-vk":
        return _export_vk(args)
    return 0


def _abruf(args: argparse.Namespace) -> int:
    import requests

    from wsdatev.abruf.basis import Ablage
    from wsdatev.config import get_credential

    s = requests.Session()
    if args.anbieter == "paypal":
        from wsdatev.abruf import paypal

        c = get_credential("wsdatev-paypal")
        abl = Ablage(args.ziel, "paypal", "haupt", args.monat)
        n = paypal.abrufen(s, c.user, c.password, args.monat, abl)
        print(f"PayPal {args.monat}: {n} Transaktionen -> {abl.ordner}")
        return 0
    if args.anbieter == "billbee":
        from wsdatev.abruf import billbee

        key = get_credential("wsdatev-billbee-key")
        nutzer = get_credential("wsdatev-billbee")
        abl = Ablage(args.ziel, "billbee", "haupt", args.monat)
        n = billbee.abrufen(s, key.password, nutzer.user, nutzer.password, args.monat, abl)
        print(f"Billbee {args.monat}: {n} Belege -> {abl.ordner}")
        return 0
    if args.anbieter == "ebay":
        from wsdatev.abruf import ebay

        app = get_credential("wsdatev-ebay-app")
        name = "wsdatev-ebay" if args.konto in ("1", "haupt") else f"wsdatev-ebay-{args.konto}"
        konto = get_credential(name)
        abl = Ablage(args.ziel, "ebay", "haupt" if args.konto == "1" else f"konto{args.konto}", args.monat)
        import json as _json

        try:
            signatur = _json.loads(get_credential("wsdatev-ebay-signatur").password)
        except LookupError:
            signatur = None
        n = ebay.abrufen(s, app.user, app.password, konto.password, args.monat, abl, signatur)
        print(f"eBay {args.monat}: {n} Transaktionen -> {abl.ordner}")
        return 0
    if args.anbieter == "shopify":
        from wsdatev.abruf import shopify

        c = get_credential("wsdatev-shopify-lesen")
        abl = Ablage(args.ziel, "shopify", "haupt", args.monat)
        shop = args.shop or (lade_kontierung(Path("config/kontierung_jtl2datev.yaml")).get("shopify") or {}).get("shop")
        if not shop:
            print("Shopify: --shop xxx.myshopify.com angeben")
            return 2
        try:
            tok = get_credential("wsdatev-shopify-token").password
        except LookupError:
            tok = None
        n = shopify.abrufen(s, shop, c.user, c.password, args.monat, abl, tok)
        print(f"Shopify {args.monat}: {n} Transaktionen -> {abl.ordner}")
        return 0
    if args.anbieter == "kaufland":
        from wsdatev.abruf import kaufland

        c = get_credential("wsdatev-kaufland")
        abl = Ablage(args.ziel, "kaufland", "haupt", args.monat)
        n = kaufland.abrufen(s, c.user, c.password, args.monat, abl)
        print(f"Kaufland {args.monat}: {n} Buchungsreports -> {abl.ordner}")
        return 0
    if args.anbieter == "mollie":
        from wsdatev.abruf import mollie

        c = get_credential("wsdatev-mollie")
        abl = Ablage(args.ziel, "mollie", "haupt", args.monat)
        n = mollie.abrufen(s, c.password, args.monat, abl)
        print(f"Mollie {args.monat}: {n} Zahlungen -> {abl.ordner}")
        return 0
    from wsdatev.abruf import amazon

    app = get_credential("wsdatev-amazon-app")
    konto = get_credential(f"wsdatev-amazon-{args.konto}")
    abl = Ablage(args.ziel, "amazon", f"konto{args.konto}", args.monat)
    n = amazon.abrufen(s, app.user, app.password, konto.password, args.monat, abl)
    print(f"Amazon Konto {args.konto} {args.monat}: {n} Abrechnungsberichte -> {abl.ordner}")
    return 0


def _export_amazon(args: argparse.Namespace) -> int:
    from datetime import date, datetime, timedelta

    import yaml

    from wsdatev import amazon_buchung as ab
    from wsdatev.extf import Kopf, schreibe_buchungsstapel

    j, m = (int(x) for x in args.monat.split("-"))
    von = date(j, m, 1)
    bis = date(j + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    kont = lade_kontierung(args.kontierung)
    if not (args.positionen and args.koepfe):
        from wsdatev import jtl

        kusers = [int(x) for x in args.kusers.split(",")]
        vor = date(j - (m == 1), (m - 2) % 12 + 1, 1)
        nach_ende = date(bis.year + (bis.month == 12), bis.month % 12 + 1, 1)
        einz_bis = date(nach_ende.year + (nach_ende.month == 12), nach_ende.month % 12 + 1, 1)
        werte = dict(kusers=kusers, von=von, bis=nach_ende, einz_von=vor, einz_bis=einz_bis)
        cte = jtl.sql_vorlage("amazon_settlements.sql", **werte)
        roh = Path("exports") / "rohdaten" / "amazon" / "jtl" / args.monat
        skript = args.jtl_skript or jtl.STANDARD_SKRIPT
        args.positionen = jtl.abfrage_csv(cte + jtl.sql_vorlage("amazon_pos.sql"), roh / "positionen.csv", skript)
        args.koepfe = jtl.abfrage_csv(cte + jtl.sql_vorlage("amazon_koepfe.sql"), roh / "koepfe.csv", skript)
    pos = ab.lese_csv(args.positionen, ab.POS_SPALTEN)
    koepfe = ab.lese_csv(args.koepfe, ab.KOPF_SPALTEN)
    buchungen, befunde = ab.baue_buchungen(pos, koepfe, kont["amazon_marktplaetze"], von, bis)
    d = kont.get("datev", {})
    kopf = Kopf(berater_nr=int(d.get("berater_nr", 0)), mandant_nr=int(d.get("mandant_nr", 0)),
                wj_beginn=date(j, 1, 1), sachkontenlaenge=int(d.get("sachkontenlaenge", 4)),
                datum_von=von, datum_bis=bis, bezeichnung=f"Amazon {j}/{m:02d}")
    ziel = args.ziel or Path("exports") / f"EXTF_Amazon_{args.monat}.csv"
    schreibe_buchungsstapel(ziel, kopf, buchungen, Path("config/extf_buchungsstapel_kopf.csv"),
                            erstellt=datetime.now())
    fehler = [b for b in befunde if b.art == "fehler"]
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(fehler)} Fehler, {len(befunde) - len(fehler)} Warnungen")
    for b in befunde[:50]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 1 if fehler else 0


def _monat(monat: str):
    from datetime import date, timedelta

    j, m = (int(x) for x in monat.split("-"))
    von = date(j, m, 1)
    return j, m, von, date(j + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def _schreibe(ziel: Path, kont: dict, j: int, m: int, von, bis, buchungen, name: str) -> None:
    from datetime import date, datetime

    from wsdatev.extf import Kopf, schreibe_buchungsstapel

    d = kont.get("datev", {})
    kopf = Kopf(berater_nr=int(d.get("berater_nr", 0)), mandant_nr=int(d.get("mandant_nr", 0)),
                wj_beginn=date(j, 1, 1), sachkontenlaenge=int(d.get("sachkontenlaenge", 4)),
                datum_von=von, datum_bis=bis, bezeichnung=f"{name} {j}/{m:02d}")
    schreibe_buchungsstapel(ziel, kopf, buchungen, Path("config/extf_buchungsstapel_kopf.csv"),
                            erstellt=datetime.now())


def _export_paypal(args: argparse.Namespace) -> int:
    import csv
    import json
    from datetime import timedelta

    import yaml

    from wsdatev import paypal_buchung as pb

    j, m, von, bis = _monat(args.monat)
    kont = lade_kontierung(args.kontierung)
    tx_pfad = args.transaktionen or Path("exports") / "rohdaten" / "paypal" / "haupt" / args.monat / "transaktionen.json"
    transaktionen = json.loads(tx_pfad.read_text(encoding="utf-8"))
    if not args.belege:
        from wsdatev import jtl

        sql = jtl.sql_vorlage("paypal_belege.sql", von=von - timedelta(days=75), bis=bis + timedelta(days=3))
        args.belege = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "paypal" / "jtl" / args.monat / "belege.csv",
                                      args.jtl_skript or jtl.STANDARD_SKRIPT)
    with args.belege.open(encoding="utf-8-sig", newline="") as fh:
        belege = pb.lese_belege(csv.DictReader(fh, delimiter=";"))
    za = {str(k): str(v) for k, v in (kont.get("debitor_je_zahlungsart") or {}).items()}
    buchungen, befunde = pb.baue_buchungen(transaktionen, belege, kont["paypal"], za, von, bis)
    ziel = args.ziel or Path("exports") / f"EXTF_PayPal_{args.monat}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "PayPal")
    fehler = [b for b in befunde if b.art == "fehler"]
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(fehler)} Fehler, "
          f"{sum(b.art == 'warnung' for b in befunde)} Warnungen")
    for b in befunde[:60]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 1 if fehler else 0


def _export_vk(args: argparse.Namespace) -> int:
    import csv
    from datetime import date, timedelta

    import yaml

    from wsdatev import vk_buchung as vb

    j, m, von, bis = _monat(args.monat)
    if args.teil == 1:
        bis = date(j, m, 20)
    elif args.teil == 2:
        von = date(j, m, 21)
    kont = lade_kontierung(args.kontierung)
    if not args.belege:
        from wsdatev import jtl

        sql = jtl.sql_vorlage("vk_belege.sql", von=von, bis=bis + timedelta(days=1))
        args.belege = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "vk" / "jtl" / f"{args.monat}_t{args.teil}.csv",
                                      args.jtl_skript or jtl.STANDARD_SKRIPT)
    with args.belege.open(encoding="utf-8-sig", newline="") as fh:
        zeilen = list(csv.DictReader(fh, delimiter=";"))
    za = {str(k): str(v) for k, v in (kont.get("debitor_je_zahlungsart") or {}).items()}
    frei = kont.get("zahlungsarten_freigegeben")
    buchungen, befunde = vb.baue_buchungen(zeilen, kont["vk"], za, von, bis,
                                           {str(x) for x in frei} if frei is not None else None)
    teil = f"_T{args.teil}" if args.teil else ""
    ziel = args.ziel or Path("exports") / f"EXTF_VK_{args.monat}{teil}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "VK-Belege")
    fehler = [b for b in befunde if b.art == "fehler"]
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(fehler)} Fehler, {len(befunde) - len(fehler)} Warnungen")
    for b in befunde[:60]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 1 if fehler else 0


def _export_otto(args: argparse.Namespace) -> int:
    import yaml

    from wsdatev import otto_buchung as ob

    j, m, von, bis = _monat(args.monat)
    kont = lade_kontierung(args.kontierung)
    import csv
    from datetime import timedelta

    if not args.gutschriften:
        from wsdatev import jtl

        sql = jtl.sql_vorlage("otto_gutschriften.sql", von=von - timedelta(days=5), bis=bis + timedelta(days=2))
        args.gutschriften = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "otto" / "jtl" / f"{args.monat}.csv",
                                            args.jtl_skript or jtl.STANDARD_SKRIPT)
    with args.gutschriften.open(encoding="utf-8-sig", newline="") as fh:
        gs = list(csv.DictReader(fh, delimiter=";"))
    buchungen, befunde = ob.baue_buchungen(ob.lese_kontoauszug(args.datei), kont["otto"], von, bis, gs)
    ziel = args.ziel or Path("exports") / f"EXTF_OTTO_{args.monat}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "OTTO")
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(befunde)} Fehler")
    for b in befunde[:60]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 1 if befunde else 0


def _monat_export(args: argparse.Namespace) -> int:
    """Führt die Module nacheinander aus; ein Fehler in einem Modul hält die anderen nicht auf."""
    import contextlib
    import io
    from datetime import datetime

    ordner = args.ziel or Path("exports") / args.monat
    ordner.mkdir(parents=True, exist_ok=True)
    t = f"_T{args.teil}" if args.teil else ""
    gemeinsam = dict(monat=args.monat, kontierung=args.kontierung, jtl_skript=args.jtl_skript)
    schritte: list[tuple[str, Any]] = [
        ("VK", lambda: _export_vk(argparse.Namespace(**gemeinsam, teil=args.teil, belege=None,
                                                      ziel=ordner / f"EXTF_VK_{args.monat}{t}.csv"))),
    ]
    if args.teil != 1:
        schritte.append(("Amazon", lambda: _export_amazon(argparse.Namespace(
            **gemeinsam, positionen=None, koepfe=None, kusers="3,14", ziel=ordner / f"EXTF_Amazon_{args.monat}.csv"))))
        if not args.ohne_abruf:
            schritte.append(("PayPal-Abruf", lambda: _abruf(argparse.Namespace(
                anbieter="paypal", monat=args.monat, konto="1", ziel=Path("exports"), shop=None))))
        schritte.append(("PayPal", lambda: _export_paypal(argparse.Namespace(
            **gemeinsam, transaktionen=None, belege=None, ziel=ordner / f"EXTF_PayPal_{args.monat}.csv"))))
        if not args.ohne_abruf:
            schritte.append(("Mollie-Abruf", lambda: _abruf(argparse.Namespace(
                anbieter="mollie", monat=args.monat, konto="1", ziel=Path("exports"), shop=None))))
        schritte.append(("Mollie", lambda: _export_mollie(argparse.Namespace(
            **gemeinsam, belege=None, gutschriften=None, ziel=ordner / f"EXTF_Mollie_{args.monat}.csv"))))
        # Shopify vorerst ohne automatischen Abruf: der Shop gehört zur Organisation des Shopify-JTL-Connectors;
        # wiederholte Anmeldeversuche sind dort ausdrücklich unerwünscht. Export nur, wenn Rohdaten vorliegen.
        if (Path("exports") / "rohdaten" / "shopify" / "haupt" / args.monat / "transaktionen.json").exists():
            schritte.append(("Shopify", lambda: _export_shopify(argparse.Namespace(
                **gemeinsam, belege=None, auszahlungs_csv=None, ziel=ordner / f"EXTF_Shopify_{args.monat}.csv"))))
        if not args.ohne_abruf:
            schritte.append(("eBay-Abruf", lambda: _abruf(argparse.Namespace(
                anbieter="ebay", monat=args.monat, konto="1", ziel=Path("exports"), shop=None))))
        schritte.append(("eBay", lambda: _export_ebay(argparse.Namespace(
            **gemeinsam, konto="1", belege=None, ziel=ordner / f"EXTF_eBay_{args.monat}.csv"))))
        if args.otto_datei:
            schritte.append(("OTTO", lambda: _export_otto(argparse.Namespace(
                monat=args.monat, datei=args.otto_datei, kontierung=args.kontierung, gutschriften=None,
                jtl_skript=args.jtl_skript,
                ziel=ordner / f"EXTF_OTTO_{args.monat}.csv"))))
    protokoll = [f"wsdatev Monatsexport {args.monat} Teil {args.teil or 'ganz'} – {datetime.now():%d.%m.%Y %H:%M}", ""]
    gesamt = 0
    for name, schritt in schritte:
        puffer = io.StringIO()
        try:
            with contextlib.redirect_stdout(puffer):
                rc = schritt()
            status = "OK" if rc == 0 else "MIT FEHLERN"
        except Exception as e:  # noqa: BLE001 – Modulfehler protokollieren, weitermachen
            rc, status = 1, f"ABGEBROCHEN: {type(e).__name__}: {str(e)[:300]}"
        gesamt |= rc
        protokoll += [f"== {name}: {status}", puffer.getvalue().rstrip(), ""]
        print(f"{name}: {status}")
    if args.teil != 1 and not args.otto_datei:
        protokoll.append("Hinweis: OTTO ausgelassen (--otto-datei fehlt).")
    protokoll.append("Nicht automatisch: Kaufland (gesperrt), Shopify (Zugang wird geklärt), Billbee.")
    (ordner / "protokoll.txt").write_text("\n".join(protokoll) + "\n", encoding="utf-8")
    print(f"Protokoll: {ordner / 'protokoll.txt'}")
    return gesamt


def _shopify_anmelden(args: argparse.Namespace) -> int:
    import secrets
    import webbrowser

    import requests

    from wsdatev.abruf import shopify
    from wsdatev.config import get_credential, speichere_credential

    app = get_credential("wsdatev-shopify-lesen")
    shop = args.shop or (lade_kontierung(Path("config/kontierung_jtl2datev.yaml")).get("shopify") or {}).get("shop")
    import time

    state_datei = Path("exports") / "rohdaten" / "shopify" / "anmelde_state.txt"
    if args.rueckleitung_datei:
        state = state_datei.read_text(encoding="utf-8").strip()
        ende = time.time() + args.warten * 60
        while not args.rueckleitung_datei.exists():
            if time.time() > ende:
                print("Keine Rückleitung erhalten.")
                return 2
            time.sleep(5)
        time.sleep(2)
        zurueck = args.rueckleitung_datei.read_text(encoding="utf-8-sig").strip()
        args.rueckleitung_datei.unlink()
    else:
        state = secrets.token_urlsafe(16)
        url = shopify.anmelde_url(shop, app.user, state)
        if args.nur_link:
            state_datei.parent.mkdir(parents=True, exist_ok=True)
            state_datei.write_text(state, encoding="utf-8")
            print(url)
            return 0
        print("Im Browser im Shop anmelden und „Installieren“ klicken. Danach lädt eine Seite NICHT (localhost) –")
        print("das ist richtig. Falls sich kein Browser öffnet, diese Adresse öffnen:\n", url)
        webbrowser.open(url)
        zurueck = input("Komplette Adresse aus der Adresszeile hier einfügen und Enter: ")
    code = shopify.pruefe_rueckleitung(zurueck, app.password, state, shop)
    antwort = shopify.code_tauschen(requests.Session(), shop, app.user, app.password, code)
    fehlend = set(shopify.SCOPES.split(",")) - set((antwort.get("scope") or "").split(","))
    n = speichere_credential("wsdatev-shopify-token", shop, antwort["access_token"])
    print(f"Gespeichert unter wsdatev-shopify-token ({n} Eintrag/Einträge)."
          + (f" Achtung, Rechte fehlen: {', '.join(sorted(fehlend))}" if fehlend else " Rechte OK."))
    return 0


def _tresor_eintragen(args: argparse.Namespace) -> int:
    import getpass

    from wsdatev.config import get_credential, speichere_credential

    benutzer = args.benutzer or input("Benutzername (leer lassen, wenn keiner): ").strip() or args.name
    geheim = getpass.getpass("Geheimnis einfügen (Eingabe bleibt unsichtbar) und Enter drücken: ").strip()
    if not geheim:
        print("Nichts eingegeben, nichts gespeichert.")
        return 2
    n = speichere_credential(args.name, benutzer, geheim)
    ok = get_credential(args.name).password == geheim
    print(f"Gespeichert unter {args.name} ({n} Eintrag/Einträge), Prüfung: {'OK' if ok else 'FEHLER'}")
    return 0 if ok else 1


def _export_billbee(args: argparse.Namespace) -> int:
    import json

    from wsdatev import billbee_buchung as bb

    j, m, von, bis = _monat(args.monat)
    kont = lade_kontierung(args.kontierung)
    roh = Path("exports") / "rohdaten" / "billbee" / "haupt" / args.monat
    rechnungen = json.loads((roh / "rechnungen.json").read_text(encoding="utf-8"))
    auf_pfad = roh / "auftraege.json"
    auftraege = bb.auftragsdaten(json.loads(auf_pfad.read_text(encoding="utf-8"))) if auf_pfad.exists() else {}
    buchungen, hinweise = bb.baue_buchungen(rechnungen, kont["billbee"], von, bis, auftraege=auftraege)
    ziel = args.ziel or Path("exports") / f"EXTF_Billbee_{args.monat}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "Billbee")
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(hinweise)} Hinweise")
    for h in hinweise[:30]:
        print("  " + h)
    return 0


def _ebay_signaturschluessel(args: argparse.Namespace) -> int:
    """Einmalig: Ed25519-Signaturschlüssel bei eBay erzeugen und im Tresor ablegen (ohne Anzeige)."""
    import json

    import requests

    from wsdatev.abruf import ebay
    from wsdatev.config import get_credential, speichere_credential

    if not args.neu:
        try:
            get_credential("wsdatev-ebay-signatur")
            print("wsdatev-ebay-signatur liegt schon im Tresor (--neu erzeugt einen weiteren).")
            return 0
        except LookupError:
            pass
    app = get_credential("wsdatev-ebay-app")
    k = ebay.signaturschluessel_erzeugen(requests.Session(), app.user, app.password)
    n = speichere_credential("wsdatev-ebay-signatur", k["signingKeyId"],
                             json.dumps({"jwe": k["jwe"], "privateKey": k["privateKey"]}))
    ok = json.loads(get_credential("wsdatev-ebay-signatur").password)["jwe"] == k["jwe"]
    print(f"Signaturschlüssel gespeichert unter wsdatev-ebay-signatur ({n} Einträge), Prüfung: {'OK' if ok else 'FEHLER'}")
    return 0 if ok else 1


def _ebay_anmelden(args: argparse.Namespace) -> int:
    """Einmalig: Browser-Anmeldung als Verkäufer, Code gegen Refresh Token tauschen, im Tresor ablegen.
    Das Token wird nie angezeigt."""
    import webbrowser

    import requests

    from wsdatev.abruf import ebay
    from wsdatev.config import get_credential, speichere_credential

    app = get_credential("wsdatev-ebay-app")
    runame = args.runame or input("RuName (developer.ebay.com > User Tokens, beginnt meist mit dem Firmennamen): ").strip()
    url = ebay.anmelde_url(app.user, runame)
    print("Im Browser als", args.benutzer, "anmelden und zustimmen. Falls sich kein Browser öffnet:\n", url)
    webbrowser.open(url)
    code = ebay.code_aus_url(input("Danach die komplette Adresse aus der Adresszeile hier einfügen: "))
    if not code:
        print("Kein Code in der Adresse gefunden.")
        return 2
    refresh = ebay.refresh_token_holen(requests.Session(), app.user, app.password, runame, code)
    dienst = "wsdatev-ebay" if args.konto in ("1", "haupt") else f"wsdatev-ebay-{args.konto}"
    n = speichere_credential(dienst, args.benutzer, refresh)
    zurueck = get_credential(dienst).password == refresh
    print(f"Gespeichert unter {dienst} (Benutzer {args.benutzer}, {n} Eintrag/Einträge), Prüfung: "
          f"{'OK' if zurueck else 'FEHLER'}. Test: python -m wsdatev abruf ebay --monat JJJJ-MM")
    return 0


def _export_ebay(args: argparse.Namespace) -> int:
    import csv
    import json
    from datetime import timedelta

    from wsdatev import ebay_buchung as eb

    j, m, von, bis = _monat(args.monat)
    kont = lade_kontierung(args.kontierung)
    konten = next(x for x in kont["ebay_konten"] if str(x.get("nr")) == str(args.konto))
    roh = Path("exports") / "rohdaten" / "ebay" / ("haupt" if str(args.konto) == "1" else f"konto{args.konto}") / args.monat
    tx = json.loads((roh / "transaktionen.json").read_text(encoding="utf-8"))
    po = json.loads((roh / "auszahlungen.json").read_text(encoding="utf-8"))
    if not args.belege:
        from wsdatev import jtl

        from datetime import date as _date

        stand = (_date.fromisoformat(args.stand) if getattr(args, "stand", None) else _date.today()) + timedelta(days=1)
        sql = jtl.sql_vorlage("ebay_belege.sql", von=von - timedelta(days=90), bis=bis + timedelta(days=10),
                              stand=stand)
        args.belege = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "ebay" / "jtl" / f"{args.monat}.csv",
                                      args.jtl_skript or jtl.STANDARD_SKRIPT)
    with args.belege.open(encoding="utf-8-sig", newline="") as fh:
        belege = list(csv.DictReader(fh, delimiter=";"))
    buchungen, befunde = eb.baue_buchungen(tx, po, belege, konten, von, bis)
    ziel = args.ziel or Path("exports") / f"EXTF_eBay_{args.monat}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "eBay")
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(befunde)} Warnungen")
    for b in befunde[:60]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 0


def _export_shopify(args: argparse.Namespace) -> int:
    import csv
    import json
    from datetime import timedelta

    from wsdatev import shopify_buchung as sb

    j, m, von, bis = _monat(args.monat)
    kont = lade_kontierung(args.kontierung)
    roh = Path("exports") / "rohdaten" / "shopify" / "haupt" / args.monat
    if getattr(args, "auszahlungs_csv", None):
        transaktionen, namen = sb.lese_auszahlungs_csv(args.auszahlungs_csv)
    else:
        transaktionen = json.loads((roh / "transaktionen.json").read_text(encoding="utf-8"))
        namen_datei = roh / "bestellungen.json"
        namen = json.loads(namen_datei.read_text(encoding="utf-8")) if namen_datei.exists() else {}
    if not args.belege:
        from wsdatev import jtl

        sql = jtl.sql_vorlage("shopify_belege.sql", von=von - timedelta(days=60), bis=bis + timedelta(days=10))
        args.belege = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "shopify" / "jtl" / f"{args.monat}.csv",
                                      args.jtl_skript or jtl.STANDARD_SKRIPT)
    with args.belege.open(encoding="utf-8-sig", newline="") as fh:
        belege = list(csv.DictReader(fh, delimiter=";"))
    buchungen, befunde = sb.baue_buchungen(transaktionen, namen, belege, kont["shopify"],
                                           kont.get("debitor_je_zahlungsart") or {}, von, bis)
    ziel = args.ziel or Path("exports") / f"EXTF_Shopify_{args.monat}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "Shopify")
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(befunde)} Hinweise/Warnungen")
    for b in befunde[:60]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 0


def _export_mollie(args: argparse.Namespace) -> int:
    import csv
    import json
    from datetime import timedelta

    from wsdatev import mollie_buchung as mb

    j, m, von, bis = _monat(args.monat)
    kont = lade_kontierung(args.kontierung)
    roh = Path("exports") / "rohdaten" / "mollie" / "haupt" / args.monat
    zahlungen = json.loads((roh / "zahlungen.json").read_text(encoding="utf-8"))
    abrechnungen = json.loads((roh / "abrechnungen.json").read_text(encoding="utf-8"))
    if not args.belege:
        from wsdatev import jtl

        sql = jtl.sql_vorlage("mollie_belege.sql", von=von - timedelta(days=60), bis=bis + timedelta(days=10))
        args.belege = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "mollie" / "jtl" / f"{args.monat}.csv",
                                      args.jtl_skript or jtl.STANDARD_SKRIPT)
    with args.belege.open(encoding="utf-8-sig", newline="") as fh:
        belege = list(csv.DictReader(fh, delimiter=";"))
    erstattungen: list = []
    for name in ("erstattungen.json", "rueckbelastungen.json"):
        if (roh / name).exists():
            erstattungen += json.loads((roh / name).read_text(encoding="utf-8"))
    gutschriften: list = []
    if erstattungen:
        gs_datei = getattr(args, "gutschriften", None)
        if not gs_datei:
            from wsdatev import jtl

            sql = jtl.sql_vorlage("mollie_gutschriften.sql", von=von - timedelta(days=1), bis=bis + timedelta(days=2))
            gs_datei = jtl.abfrage_csv(sql, Path("exports") / "rohdaten" / "mollie" / "jtl" / f"{args.monat}_gs.csv",
                                       args.jtl_skript or jtl.STANDARD_SKRIPT)
        with Path(gs_datei).open(encoding="utf-8-sig", newline="") as fh:
            gutschriften = list(csv.DictReader(fh, delimiter=";"))
    buchungen, befunde = mb.baue_buchungen(zahlungen, abrechnungen, belege, kont["mollie"],
                                           kont.get("debitor_je_zahlungsart") or {},
                                           str((kont.get("vk") or {}).get("standard_debitor", 20000)), von, bis,
                                           erstattungen, gutschriften)
    ziel = args.ziel or Path("exports") / f"EXTF_Mollie_{args.monat}.csv"
    _schreibe(ziel, kont, j, m, von, bis, buchungen, "Mollie")
    print(f"{len(buchungen)} Buchungen -> {ziel}; {len(befunde)} Warnungen")
    for b in befunde[:60]:
        print(f"  {b.art}: {b.text} ({b.betrag})")
    return 0
