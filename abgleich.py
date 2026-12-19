"""Drei-Wege-Abgleich für fiktive Einkaufspositionen. Verarbeitet nur lokale CSV-Daten."""

import csv
import re
import sys
from pathlib import Path


SPALTEN = ["Fall", "Bestellt", "Geliefert", "Berechnet", "Preis Bestellung", "Preis Rechnung"]
HILFE = """Bestellung, Wareneingang und Rechnung vergleichen

  python abgleich.py                 Sechs Beispiele aus beispiel.csv
  python abgleich.py muster.csv      Eigene fiktive Fälle aus einer lokalen Datei

CSV in UTF-8, getrennt durch Semikolon. Kopfzeile wie in beispiel.csv.
Jede Zeile steht für eine einzelne Bestellposition mit einem Wareneingangsstand
und einer Rechnung. Mengen in ganzen Stück, Nettopreise je Stück in Euro
mit zwei Nachkommastellen, z. B. 12,50. Nur die Liefermenge darf null sein.

Der Vergleich berücksichtigt keine früheren Rechnungen, Steuern, Rabatte,
Retouren oder Nebenkosten. Er erstellt Prüfhinweise und erteilt keine Freigabe.
"""


def menge(text: str, feld: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9}", text):
        raise ValueError(f"{feld} muss eine ganze Stückzahl mit höchstens neun Ziffern sein.")
    if int(text) == 0 and feld != "Geliefert":
        raise ValueError(f"{feld} muss größer als null sein.")
    return int(text)


def cent(text: str, feld: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9},[0-9]{2}", text):
        raise ValueError(f"{feld} braucht 1 bis 9 Eurostellen und zwei Centstellen, z. B. 12,50.")
    wert = int(text.replace(",", ""))
    if wert == 0:
        raise ValueError(f"{feld} muss größer als null sein.")
    return wert


def euro(wert: int) -> str:
    vorzeichen = "+" if wert > 0 else "-" if wert < 0 else ""
    ganze, rest = divmod(abs(wert), 100)
    return f"{vorzeichen}{ganze},{rest:02d} EUR"


def vergleichen(zeile: list[str]) -> tuple[list[str], int]:
    bestellt, geliefert, berechnet = (menge(zeile[i], SPALTEN[i]) for i in (1, 2, 3))
    vereinbart, fakturiert = (cent(zeile[i], SPALTEN[i]) for i in (4, 5))
    hinweise = []
    if geliefert == 0:
        hinweise.append("kein Wareneingang erfasst")
    elif geliefert != bestellt:
        hinweise.append(f"{bestellt} Stück bestellt, {geliefert} geliefert")
    if berechnet != geliefert:
        hinweise.append(f"{berechnet} Stück berechnet, {geliefert} geliefert")
    if fakturiert != vereinbart:
        hinweise.append(f"Preis je Stück {euro(fakturiert - vereinbart)} gegenüber Bestellung")
    differenz = berechnet * fakturiert - geliefert * vereinbart
    return hinweise, differenz


def bericht(datei: Path) -> str:
    ergebnisse = []
    kennungen = set()
    auffaellig = 0
    with datei.open(encoding="utf-8-sig", newline="") as quelle:
        daten = csv.reader(quelle, delimiter=";", strict=True)
        if next(daten, None) != SPALTEN:
            raise ValueError("Erwartete Kopfzeile fehlt oder ist falsch.\n" + ";".join(SPALTEN))
        for zeile in daten:
            if not zeile:
                continue
            try:
                if len(zeile) != len(SPALTEN):
                    raise ValueError("Genau sechs Felder je Position erwartet.")
                fall = zeile[0]
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,23}", fall):
                    raise ValueError("Kurze Fallkennung wie F01 oder B-202 verwenden.")
                if fall.upper() in kennungen:
                    raise ValueError("Fallkennung bereits vergeben.")
                kennungen.add(fall.upper())
                hinweise, differenz = vergleichen(zeile)
            except ValueError as fehler:
                raise ValueError(f"Zeile {daten.line_num} – {fehler}") from fehler
            if hinweise:
                auffaellig += 1
            text = " · ".join(hinweise) or "Mengen und Stückpreis stimmen überein"
            ergebnisse.append(f"{fall}  {text}\n     Nettodifferenz {euro(differenz)}")
    if not ergebnisse:
        raise ValueError("Es fehlen Positionen unter der Kopfzeile.")
    anzahl = len(ergebnisse)
    einheit = "Position" if anzahl == 1 else "Positionen"
    return "\n\n".join([
        "Nettodifferenz = berechneter Betrag minus gelieferte Menge zum Bestellpreis.",
        *ergebnisse,
        f"{auffaellig} von {anzahl} {einheit} mit Prüfhinweisen. Keine Zahlungsfreigabe.",
    ])


def main(argumente: list[str]) -> int:
    if argumente in (["-h"], ["--hilfe"], ["--help"]):
        print(HILFE)
        return 0
    if len(argumente) > 1 or (argumente and argumente[0].startswith("-")):
        print(HILFE, file=sys.stderr)
        return 2
    datei = Path(argumente[0]) if argumente else Path(__file__).with_name("beispiel.csv")
    try:
        ausgabe = bericht(datei)
    except UnicodeDecodeError:
        print("Die CSV-Datei muss in UTF-8 gespeichert sein.", file=sys.stderr)
        return 2
    except OSError:
        print("Datei nicht lesbar. Bitte Pfad und Leserechte prüfen.", file=sys.stderr)
        return 2
    except csv.Error:
        print("CSV-Format ungültig. Bitte Feldlängen und Anführungszeichen prüfen.", file=sys.stderr)
        return 2
    except ValueError as fehler:
        print(f"Eingabefehler – {fehler}", file=sys.stderr)
        return 2
    print(ausgabe)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
