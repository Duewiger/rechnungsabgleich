"""Ausführen mit python -B -m unittest -v test_abgleich."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import abgleich


KOPF = "Fall;Bestellt;Geliefert;Berechnet;Preis Bestellung;Preis Rechnung\n"
MUSTER = "A1;20;20;20;12,50;12,50\n"


def aufruf(*argumente):
    ausgabe, fehler = io.StringIO(), io.StringIO()
    with redirect_stdout(ausgabe), redirect_stderr(fehler):
        code = abgleich.main(list(argumente))
    return code, ausgabe.getvalue(), fehler.getvalue()


def dateitest(inhalt):
    # Alle Testdateien außer der mitgelieferten CSV bleiben im Arbeitsspeicher.
    with patch.object(Path, "open", return_value=io.TextIOWrapper(
        io.BytesIO(inhalt), encoding="utf-8-sig", newline=""
    )):
        return aufruf("muster.csv")


class AbgleichTest(unittest.TestCase):
    def test_beispieldatei(self):
        code, ausgabe, fehler = aufruf()
        self.assertEqual((code, fehler), (0, ""))
        self.assertIn("5 von 6 Positionen mit Prüfhinweisen. Keine Zahlungsfreigabe.", ausgabe)
        bloecke = ausgabe.split("\n\n")[1:-1]
        self.assertEqual(len(bloecke), 6)
        self.assertIn("F01  Mengen und Stückpreis stimmen überein", bloecke[0])
        self.assertIn("F02  22 Stück berechnet, 20 geliefert\n     Nettodifferenz +25,00 EUR", bloecke[1])
        self.assertIn("20 Stück berechnet, 18 geliefert", bloecke[2])
        self.assertIn("Preis je Stück +0,50 EUR", bloecke[3])
        self.assertIn("Nettodifferenz +10,00 EUR", bloecke[3])
        self.assertIn("20 Stück bestellt, 12 geliefert", bloecke[4])
        self.assertIn("Nettodifferenz 0,00 EUR", bloecke[4])

    def test_gleiche_summe_verdeckt_zwei_abweichungen(self):
        hinweise, differenz = abgleich.vergleichen("F06;5;5;4;10,00;12,50".split(";"))
        self.assertEqual(differenz, 0)
        self.assertEqual(len(hinweise), 2)

    def test_kein_wareneingang(self):
        hinweise, differenz = abgleich.vergleichen("A;2;0;2;3,50;3,50".split(";"))
        self.assertIn("kein Wareneingang erfasst", hinweise)
        self.assertEqual(differenz, 700)

    def test_kleinere_rechnung_auf_den_cent(self):
        hinweise, differenz = abgleich.vergleichen("A;3;3;3;0,30;0,29".split(";"))
        self.assertIn("-0,01 EUR", hinweise[0])
        self.assertEqual(abgleich.euro(differenz), "-0,03 EUR")

    def test_ueberlieferung_trotz_passender_rechnung(self):
        hinweise, differenz = abgleich.vergleichen("A;3;4;4;1,00;1,00".split(";"))
        self.assertEqual(hinweise, ["3 Stück bestellt, 4 geliefert"])
        self.assertEqual(differenz, 0)

    def test_bom_und_windows_zeilenenden(self):
        daten = (KOPF + MUSTER).replace("\n", "\r\n").encode("utf-8-sig")
        code, ausgabe, fehler = dateitest(daten)
        self.assertEqual((code, fehler), (0, ""))
        self.assertIn("0 von 1 Position mit Prüfhinweisen", ausgabe)

    def test_ungueltige_zeile_verhindert_teilbericht(self):
        for zeile in (
            "a1;1;1;1;1,00;1,00", "B;1;1;1;1,00", "B;1;1;1;1,00;1,00;",
            "B;0;1;1;1,00;1,00", "B;1;-1;1;1,00;1,00", "B;1;1;0;1,00;1,00",
            "B;1;1;1,5;1,00;1,00", "B;1;1;1;0,00;1,00", "B;1;1;1;1.00;1,00",
            "B;1;1;1;1,00;1,001", "B;1;1;1;NaN;1,00", "B;1000000000;1;1;1,00;1,00",
            "=B;1;1;1;1,00;1,00", ";1;1;1;1,00;1,00",
        ):
            with self.subTest(zeile=zeile):
                code, ausgabe, fehler = dateitest((KOPF + MUSTER + zeile).encode())
                self.assertEqual((code, ausgabe), (2, ""))
                self.assertIn("Zeile 3", fehler)

    def test_dateifehler(self):
        for daten in (b"", b"\xff", KOPF.encode(), MUSTER.encode(), (KOPF + '"A;2').encode()):
            with self.subTest(daten=daten):
                code, ausgabe, fehler = dateitest(daten)
                self.assertEqual((code, ausgabe), (2, ""))
                self.assertTrue(fehler)
        with patch.object(Path, "open", side_effect=FileNotFoundError):
            self.assertEqual(aufruf("fehlt.csv")[:2], (2, ""))

    def test_hilfe_und_falsche_argumente(self):
        self.assertIn("UTF-8", aufruf("--hilfe")[1])
        self.assertEqual(aufruf("--unbekannt")[0], 2)
        self.assertEqual(aufruf("a.csv", "b.csv")[0], 2)


if __name__ == "__main__":
    unittest.main()
