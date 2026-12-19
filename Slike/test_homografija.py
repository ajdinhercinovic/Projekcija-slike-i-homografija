"""Pokretanje: python -m unittest -v test_homografija"""
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from homografija import (
    homografija_numpy, izracunaj_homografije, preslikaj_logo,
    preslikaj_tacke, sacuvaj_sliku, ucitaj_sliku, uglovi_loga,
    validiraj_cetverougao,
)


class TestHomografija(unittest.TestCase):
    def setUp(self):
        self.arena = np.full((100, 120, 3), (20, 90, 150), np.uint8)
        self.logo = np.full((11, 21, 3), (220, 160, 40), np.uint8)
        self.cilj = np.array([[20, 30], [40, 30], [40, 40], [20, 40]])

    def test_identitet(self):
        src = uglovi_loga(self.logo)
        np.testing.assert_allclose(homografija_numpy(src, src), np.eye(3), atol=1e-12)

    def test_translacija(self):
        a = izracunaj_homografije(self.logo, self.cilj)
        H = np.array([[1, 0, 20], [0, 1, 30], [0, 0, 1]])
        np.testing.assert_allclose(a.H_numpy, H, atol=1e-10)
        np.testing.assert_allclose(a.H_opencv, H, atol=1e-10)

    def test_poznato_projektivno_preslikavanje(self):
        H = np.array([[2., -.2, 40], [.1, 1.7, 24], [.01, .003, 1.]])
        src = uglovi_loga(self.logo)
        dst = preslikaj_tacke(H, src)
        a = izracunaj_homografije(self.logo, dst, "NumPy (DLT/SVD)")
        np.testing.assert_allclose(a.H_numpy, H, atol=1e-10)
        self.assertLess(a.greska_numpy, 1e-8)
        self.assertLess(a.greska_opencv, 1e-4)
        self.assertLess(a.razlika_mreze, 1e-4)
        np.testing.assert_allclose(a.H, a.H_numpy)

    def test_degenerisane_tacke(self):
        nepravilne = [
            [[20, 30], [20, 40], [40, 40], [40, 30]],  # obrnut smjer
            [[20, 30], [40, 40], [40, 30], [20, 40]],  # ukršteno
            [[20, 30], [40, 30], [40, 30], [20, 40]],  # ponovljena
            [[20, 30], [30, 30], [40, 30], [20, 40]],  # kolinearno
            [[20, 30], [40, 30], [25, 35], [20, 40]],  # konkavno
            [[20, 30], [22, 30], [22, 32], [20, 32]],  # premalo
            [[20, 30], [np.nan, 30], [40, 40], [20, 40]],
            [[0, 0], [100, 0], [200, 0.1], [0, 100]], # skoro kolinearno
        ]
        for t in nepravilne:
            with self.subTest(t=t), self.assertRaises(ValueError):
                validiraj_cetverougao(t)

    def test_neproziran_logo(self):
        a = izracunaj_homografije(self.logo, self.cilj)
        rezultat = preslikaj_logo(self.arena, self.logo, a)
        np.testing.assert_array_equal(rezultat[30:41, 20:41], self.logo)
        np.testing.assert_array_equal(rezultat[0, 0], self.arena[0, 0])
        np.testing.assert_array_equal(self.arena[35, 25], [20, 90, 150])

    def test_neprozirnost(self):
        a = izracunaj_homografije(self.logo, self.cilj)
        rezultat = preslikaj_logo(self.arena, self.logo, a, 0.5)
        np.testing.assert_array_equal(rezultat[35, 25], [120, 125, 95])
        np.testing.assert_array_equal(preslikaj_logo(self.arena, self.logo, a, 0), self.arena)

    def test_png_alpha(self):
        png = np.dstack((self.logo, np.full(self.logo.shape[:2], 128, np.uint8)))
        png[:, :5, 3] = 0
        a = izracunaj_homografije(png, self.cilj)
        rezultat = preslikaj_logo(self.arena, png, a)
        np.testing.assert_array_equal(rezultat[35, 22], self.arena[35, 22])
        ocekivano = np.rint(self.logo[5, 10] * (128/255) + self.arena[35, 30] * (127/255))
        np.testing.assert_array_equal(rezultat[35, 30], ocekivano)

    def test_premultiplicirani_alpha_bez_tamnih_rubova(self):
        arena = np.full((100, 120, 3), 200, np.uint8)
        logo = np.zeros((11, 21, 4), np.uint8)
        logo[:, 5:15, :3] = 200
        logo[:, 5:15, 3] = 255
        a = izracunaj_homografije(logo, [[12, 18], [90, 28], [87, 75], [8, 67]])
        rezultat = preslikaj_logo(arena, logo, a)
        np.testing.assert_array_equal(rezultat, arena)

    def test_izvan_cetverougla_nepromijenjeno(self):
        t = np.array([[28, 15], [100, 25], [92, 74], [12, 63]])
        a = izracunaj_homografije(self.logo, t)
        maska = np.zeros(self.arena.shape[:2], np.uint8)
        cv2.fillConvexPoly(maska, t.astype(np.int32), 1)
        rezultat = preslikaj_logo(self.arena, self.logo, a)
        np.testing.assert_array_equal(rezultat[maska == 0], self.arena[maska == 0])
        self.assertTrue(np.any(rezultat[maska == 1] != self.arena[maska == 1]))

    def test_unicode_datoteke(self):
        png = np.dstack((self.logo, np.full(self.logo.shape[:2], 128, np.uint8)))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "čćžšđ.png"
            sacuvaj_sliku(p, png)
            np.testing.assert_array_equal(ucitaj_sliku(p, logo=True), png)
            self.assertEqual(ucitaj_sliku(p).shape[2], 3)
            self.assertIsNone(ucitaj_sliku(Path(d) / "nedostaje.png"))


if __name__ == "__main__":
    unittest.main()

