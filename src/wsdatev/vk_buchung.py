"""Verkaufsbelege (Rechnungen, Gutschriften, Storno-Gutschriften) als Buchungsstapel.

Nachgebaut nach dem JTL2Datev-VK-Stapel 10/2026:

- eine Zeile je Beleg und Steuersatz; Konto = Debitor, Gegenkonto = Erlöskonto, brutto,
  kein BU-Schlüssel (Automatikkonten). S = Rechnung, H = Gutschrift/Storno.
- Belegdatum = Rechnungsdatum; Feld Leistungsdatum = Leistungsdatum der Rechnung.
- Abgrenzung nach Rechnungsdatum, Teil 1 = 01.–20., Teil 2 = 21.–Monatsende.
- Belege mit 0,00 werden ausgelassen. Stornierte Rechnungen bleiben (Storno über SR).
- Debitor: beim Kunden hinterlegte Debitorennummer, sonst Debitor der Zahlungsart der
  Rechnung (bei Gutschriften die der Ursprungsrechnung), sonst Standard 20000.
- Erlöskonto: Drittland 4120, EU mit USt-ID 4125, EU ohne USt-ID OSS-Konto je Land,
  Inland B2B-Kundengruppen 4409, sonst nach Steuersatz 4400/4300/4100.
- Belegfeld 1: Belegnummer; bei Amazon die Bestellnummer ('_' -> '-'). Belegfeld 2: bei
  Gutschriften die Ursprungsrechnung.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Iterable

from wsdatev.extf import Buchung

EU = {"AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IT",
      "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"}

SPALTEN = ["art", "belegnr", "ext_auftrag", "belegdatum", "leistungsdatum", "plattform", "extern",
           "kundennr", "kundengruppe", "zahlungsart", "zahlungsart_name", "kunden_debitor", "lieferland",
           "ustid", "steuereinstellung", "steuersatz", "brutto", "bezug_re", "re_steuersatz", "auftragsnr",
           "kundenname"]

# DATEV erwartet für Griechenland den Mehrwertsteuer-Code EL
DATEV_LAND = {"GR": "EL"}


@dataclass
class Befund:
    art: str
    text: str
    betrag: Decimal = Decimal(0)


def _dez(s: Any) -> Decimal:
    s = str(s or "").strip()
    if not s:
        return Decimal(0)
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return Decimal(s)


def _tag(s: str) -> date | None:
    s = (s or "").strip()[:10]
    if not s:
        return None
    if "." in s:
        d, m, j = s.split(".")
        return date(int(j), int(m), int(d))
    return date.fromisoformat(s)


def _satz(s: str) -> str:
    return f"{_dez(s):.2f}"


def _int(s: str) -> int:
    try:
        return int(_dez(s))
    except Exception:
        return 0


def erloeskonto(z: dict[str, str], vk: dict[str, Any], gutschrift: bool = False) -> tuple[str | None, str, str]:
    """(Konto, EU-Land/UStID, EU-Steuersatz) oder (None, Grund, '')."""
    land = (z.get("lieferland") or "").strip().upper()
    einst = _int(z.get("steuereinstellung", "0"))
    satz = _satz(z.get("steuersatz", "0"))
    ustid = (z.get("ustid") or "").strip()
    if einst in vk.get("steuereinstellung_drittland", [20]) or (land and land not in EU):
        return str(vk["drittland"]), "", ""
    inland = land in ("", vk.get("inland", "DE"))
    if not inland and (einst in vk.get("steuereinstellung_igl", [10]) or ustid):
        return str(vk["igl"]), ustid, ""
    if land and land != vk.get("inland", "DE"):
        oss = (vk.get("oss_konten") or {}).get(land)
        if not oss:
            return None, f"Kein OSS-Konto für {land}", ""
        return str(oss[0]), DATEV_LAND.get(land, land), f"{_dez(oss[1]):.2f}".replace(".", ",")
    # 0 % im Inland: 4100 vor der Kundengruppe (JTL2Datev). Gutschriften mit 0 % im Kopf haben
    # vorher den Satz der Ursprungsrechnung bzw. ihrer Positionen bekommen.
    if _dez(satz) == 0:
        pass
    elif _int(z.get("kundengruppe", "0")) in vk.get("b2b_kundengruppen", []):
        return str(vk["b2b_konto"]), "", ""
    konto = {_satz(k): v for k, v in (vk.get("inland_konten") or {}).items()}.get(satz)
    if konto is None:
        return None, f"Kein Inlandskonto für {satz} %", ""
    return str(konto), "", ""


def baue_buchungen(
    zeilen: Iterable[dict[str, str]],
    vk: dict[str, Any],
    debitor_je_zahlungsart: dict[str, str],
    von: date,
    bis: date,
    freigegeben: set[str] | None = None,
) -> tuple[list[Buchung], list[Befund]]:
    """``freigegeben``: Positivliste der Zahlungsarten ohne eigenen Debitor (landen bewusst auf dem
    Standard-Debitor). Ist sie gesetzt, wird jede andere Zahlungsart ohne Debitor gemeldet."""
    unbekannt: dict[str, list] = {}
    zeilen = [z for z in zeilen if (d := _tag(z["belegdatum"])) is not None and von <= d <= bis]
    befunde: list[Befund] = []
    summe_beleg: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for z in zeilen:
        summe_beleg[(z["art"], z["belegnr"])] += _dez(z["brutto"])

    buchungen: list[Buchung] = []
    for z in zeilen:
        art, nr = z["art"].strip().upper(), z["belegnr"].strip()
        betrag = _dez(z["brutto"])
        if summe_beleg[(z["art"], z["belegnr"])] == 0 or betrag == 0:
            continue   # 0,00-Belege lässt JTL2Datev aus
        kd = (z.get("kunden_debitor") or "").strip()
        debitor = kd if _int(kd) > 0 else debitor_je_zahlungsart.get((z.get("zahlungsart") or "").strip(), "")
        if not debitor:
            debitor = str(vk.get("standard_debitor", 20000))
            za = (z.get("zahlungsart") or "").strip()
            if freigegeben is not None and za not in freigegeben:
                e = unbekannt.setdefault(za, [z.get("zahlungsart_name", ""), 0, Decimal(0)])
                e[1] += 1
                e[2] += betrag
        gutschrift = art in ("GS", "SR")
        if gutschrift and _dez(z.get("steuersatz")) == 0 and (z.get("re_steuersatz") or "").strip():
            # Gutschrift mit 0 % im Kopf: Steuersatz der Ursprungsrechnung (wie JTL2Datev)
            z = {**z, "steuersatz": z["re_steuersatz"]}
        konto, eu_land, eu_satz = erloeskonto(z, vk, gutschrift)
        if konto is None:
            befunde.append(Befund("fehler", f"{nr}: {eu_land}", betrag))
            continue
        amazon = (z.get("plattform") or "").strip() in {str(x) for x in vk.get("amazon_plattformen", [])}
        beleg1 = nr
        if amazon and z.get("ext_auftrag"):
            beleg1 = z["ext_auftrag"].strip().replace("_", "-")
        sh = "H" if (gutschrift) == (betrag > 0) else "S"
        extra = {"Festschreibung": "0"}
        if not gutschrift or (z.get("bezug_re") or "").strip():
            # Gutschrift: Leistungsdatum der Ursprungsrechnung, ohne Rechnung leer
            extra["Leistungsdatum"] = (_tag(z.get("leistungsdatum", "")) or _tag(z["belegdatum"])).strftime("%d%m%Y")
        if eu_land:
            extra["EU-Land und UStID (Bestimmung)"] = eu_land
        if eu_satz:
            extra["EU-Steuersatz (Bestimmung)"] = eu_satz
        info = [("Auftrag", z.get("auftragsnr", "")), ("Externerauftrag", z.get("ext_auftrag", "")),
                ("KundenNr", z.get("kundennr", "")), ("Kundenname", z.get("kundenname", "")),
                ("Zahlungsart", z.get("zahlungsart_name", "")), ("", ""),
                ("geliefert aus", vk.get("inland", "DE")), ("geliefert nach", DATEV_LAND.get(z.get("lieferland") or "", z.get("lieferland") or "")
                                    or vk.get("inland", "DE"))]
        for i, (a, inhalt) in enumerate(info, start=1):
            if a and (inhalt or a == "Kundenname"):
                extra[f"Zusatzinformation - Art {i}"] = a
                extra[f"Zusatzinformation- Inhalt {i}"] = (inhalt or "")[:210]
        buchungen.append(Buchung(
            umsatz=abs(betrag), soll_haben=sh, konto=debitor, gegenkonto=konto,
            belegdatum=_tag(z["belegdatum"]), belegfeld1=beleg1[:36],
            belegfeld2=(z.get("bezug_re") or "")[:36] if gutschrift and not amazon else "", wkz="",
            buchungstext=(z.get("kundenname") or "")[:60], extra=extra))
    for za, (name, n, summe) in sorted(unbekannt.items()):
        befunde.append(Befund("warnung", f"Zahlungsart {za or '–'} ({name}) ohne Debitor und nicht freigegeben: "
                              f"{n} Zeilen auf Standard-Debitor", summe))
    buchungen.sort(key=lambda b: (b.belegdatum, b.belegfeld1))
    return buchungen, befunde
