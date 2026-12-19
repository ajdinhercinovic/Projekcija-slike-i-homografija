"""Matematički model homografije i spajanje slika, nezavisno od GUI-ja."""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


def ucitaj_sliku(putanja, logo=False):
    """Čita Unicode putanje; za logo čuva PNG alpha kanal."""
    try:
        podaci = np.fromfile(putanja, dtype=np.uint8)
        if not podaci.size:
            return None
        img = cv2.imdecode(podaci, cv2.IMREAD_UNCHANGED if logo else cv2.IMREAD_COLOR)
    except (OSError, cv2.error):
        return None
    if img is None:
        return None
    if img.dtype == np.uint16:
        img = np.rint(img.astype(np.float32) / 257).astype(np.uint8)
    if img.dtype != np.uint8:
        return None
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.ndim != 3 or img.shape[2] not in (3, 4) or min(img.shape[:2]) < 2:
        return None
    return img


def sacuvaj_sliku(putanja, slika):
    """Provjerava kodiranje i upis slike, uključujući Unicode putanje."""
    nastavak = Path(putanja).suffix.lower()
    if nastavak not in (".png", ".jpg", ".jpeg"):
        raise ValueError("Odaberite PNG ili JPEG format.")
    uspjeh, podaci = cv2.imencode(nastavak, slika)
    if not uspjeh:
        raise OSError("Kodiranje slike nije uspjelo.")
    podaci.tofile(putanja)


def validiraj_cetverougao(tacke, min_povrsina=16.0):
    """U slikovnim koordinatama (y prema dolje), GL-GD-DD-DL je pozitivan smjer."""
    t = np.asarray(tacke, dtype=np.float64)
    if t.shape != (4, 2) or not np.all(np.isfinite(t)):
        raise ValueError("Potrebne su četiri ispravne tačke.")
    stranice = np.roll(t, -1, axis=0) - t
    duzine = np.linalg.norm(stranice, axis=1)
    if np.any(duzine < 2):
        raise ValueError("Tačke su preblizu ili se ponavljaju.")
    sljedece = np.roll(stranice, -1, axis=0)
    kros = stranice[:, 0] * sljedece[:, 1] - stranice[:, 1] * sljedece[:, 0]
    if np.all(kros < 0):
        raise ValueError("Obrnut smjer. Označite uglove GL → GD → DD → DL.")
    if np.any(kros <= 0):
        raise ValueError("Četverougao mora biti konveksan, bez ukrštanja stranica.")
    sinus = kros / (duzine * np.roll(duzine, -1))
    if np.any(sinus < 0.01):
        raise ValueError("Tri susjedne tačke su gotovo kolinearne.")
    povrsina = 0.5 * np.sum(t[:, 0] * np.roll(t[:, 1], -1) - t[:, 1] * np.roll(t[:, 0], -1))
    if povrsina < min_povrsina:
        raise ValueError("Odabrano područje je premalo za stabilnu transformaciju.")
    return t


def uglovi_loga(slika):
    """Koordinate centara krajnjih piksela, ne širina/visina izvan slike."""
    h, w = slika.shape[:2]
    if h < 2 or w < 2:
        raise ValueError("Logotip mora imati barem 2 × 2 piksela.")
    return np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float64)


def normalizuj_tacke(t):
    """Hartley normalizacija: centroid u ishodištu, srednja udaljenost sqrt(2)."""
    t = np.asarray(t, dtype=np.float64)
    centar = t.mean(axis=0)
    udaljenost = np.linalg.norm(t - centar, axis=1).mean()
    if not np.isfinite(udaljenost) or udaljenost <= 1e-12:
        raise ValueError("Degenerisana konfiguracija tačaka.")
    s = np.sqrt(2.0) / udaljenost
    T = np.array([[s, 0, -s * centar[0]], [0, s, -s * centar[1]], [0, 0, 1]])
    return (t - centar) * s, T


def normiraj_matricu(H):
    """Homografija je određena do nenultog skalarnog faktora."""
    if not np.all(np.isfinite(H)):
        raise ValueError("Matrica homografije nije konačna.")
    norma = np.linalg.norm(H)
    if norma <= 0:
        raise ValueError("Nulta matrica homografije.")
    if abs(H[2, 2]) > 1e-12 * norma:
        H = H / H[2, 2]
    else:
        H = H / norma
        if H.flat[np.argmax(np.abs(H))] < 0:
            H = -H
    return H


def homografija_numpy(izvor, cilj):
    """Normalizovani DLT: rješava A h = 0 pomoću SVD-a (bez OpenCV)."""
    izvor = np.asarray(izvor, dtype=np.float64)
    cilj = np.asarray(cilj, dtype=np.float64)
    if izvor.shape != (4, 2) or cilj.shape != (4, 2):
        raise ValueError("DLT zahtijeva četiri para tačaka.")
    if not np.all(np.isfinite(izvor)) or not np.all(np.isfinite(cilj)):
        raise ValueError("Koordinate moraju biti konačne.")
    src, Ts = normalizuj_tacke(izvor)
    dst, Td = normalizuj_tacke(cilj)
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([-x, -y, -1, 0, 0, 0, u*x, u*y, u])
        A.append([0, 0, 0, -x, -y, -1, v*x, v*y, v])
    # A je 8×9; posljednji red Vh je vektor nul-prostora.
    _, s, Vh = np.linalg.svd(np.asarray(A), full_matrices=True)
    if s[-1] <= 1e-10 * s[0]:
        raise ValueError("Sistem homografije je singularan ili loše uslovljen.")
    H = np.linalg.solve(Td, Vh[-1].reshape(3, 3) @ Ts)
    return normiraj_matricu(H)


def preslikaj_tacke(H, tacke):
    t = np.asarray(tacke, dtype=np.float64)
    homogene = np.column_stack((t, np.ones(len(t))))
    rezultat = homogene @ H.T
    if np.any(np.abs(rezultat[:, 2]) < 1e-12):
        raise ValueError("Tačka se preslikava u beskonačnost.")
    rezultat = rezultat[:, :2] / rezultat[:, 2:3]
    if not np.all(np.isfinite(rezultat)):
        raise ValueError("Neispravne preslikane koordinate.")
    return rezultat


def rms_greska(a, b):
    return float(np.sqrt(np.mean(np.sum((np.asarray(a) - np.asarray(b))**2, axis=1))))


@dataclass
class AnalizaHomografije:
    izvor: np.ndarray
    cilj: np.ndarray
    H_opencv: np.ndarray
    H_numpy: np.ndarray
    greska_opencv: float
    greska_numpy: float
    razlika_mreze: float
    metoda: str

    @property
    def H(self):
        return self.H_numpy if self.metoda == "NumPy (DLT/SVD)" else self.H_opencv


def izracunaj_homografije(logo, tacke, metoda="OpenCV"):
    if metoda not in ("OpenCV", "NumPy (DLT/SVD)"):
        raise ValueError("Nepoznata metoda izračunavanja.")
    cilj = validiraj_cetverougao(tacke)
    izvor = uglovi_loga(logo)
    H_numpy = homografija_numpy(izvor, cilj)
    H_opencv = normiraj_matricu(cv2.getPerspectiveTransform(izvor.astype(np.float32), cilj.astype(np.float32)))
    greska_cv = rms_greska(preslikaj_tacke(H_opencv, izvor), cilj)
    greska_np = rms_greska(preslikaj_tacke(H_numpy, izvor), cilj)
    if max(greska_cv, greska_np) > 0.5:
        raise ValueError("Numerički nestabilna homografija (greška uglova > 0,5 px).")
    xs = np.linspace(0, izvor[1, 0], 5)
    ys = np.linspace(0, izvor[2, 1], 5)
    mreza = np.array([(x, y) for y in ys for x in xs])
    razlika = rms_greska(preslikaj_tacke(H_opencv, mreza), preslikaj_tacke(H_numpy, mreza))
    return AnalizaHomografije(izvor, cilj, H_opencv, H_numpy, greska_cv, greska_np, razlika, metoda)


def preslikaj_logo(arena, logo, analiza, neprozirnost=1.0):
    """Premultiplicirani alpha blending u ROI-ju; izvan četverougla ništa se ne mijenja."""
    if not 0 <= neprozirnost <= 1:
        raise ValueError("Neprozirnost mora biti između 0 i 1.")
    if arena.ndim != 3 or arena.shape[2] != 3 or arena.dtype != np.uint8:
        raise ValueError("Arena mora biti 8-bitna BGR slika.")
    if logo.ndim != 3 or logo.shape[2] not in (3, 4) or logo.dtype != np.uint8:
        raise ValueError("Logo mora biti 8-bitna BGR/BGRA slika.")
    h, w = arena.shape[:2]
    t = analiza.cilj
    if np.any(t < 0) or np.any(t[:, 0] >= w) or np.any(t[:, 1] >= h):
        raise ValueError("Sve tačke moraju biti unutar slike arene.")
    x0, y0 = np.floor(t.min(axis=0)).astype(int)
    x1, y1 = np.ceil(t.max(axis=0)).astype(int) + 1
    x1, y1 = min(x1, w), min(y1, h)
    rw, rh = x1 - x0, y1 - y0
    if neprozirnost == 0:
        return arena.copy()
    # Maska i boja prolaze istu transformaciju. Premultiplikacija
    # sprečava da RGB prozirnih piksela ili crna pozadina zagade rubove.
    alpha = (logo[:, :, 3].astype(np.float32) / 255
             if logo.shape[2] == 4 else np.ones(logo.shape[:2], np.float32))
    ulaz = np.dstack((logo[:, :, :3].astype(np.float32) * alpha[:, :, None], alpha))
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], dtype=np.float64)
    transformisano = cv2.warpPerspective(ulaz, T @ analiza.H, (rw, rh), flags=cv2.INTER_LINEAR,
                                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    maska = np.zeros((rh, rw), np.uint8)
    # Ograničenje na izabranu oblast sprečava prelivanje interpolacije.
    cv2.fillConvexPoly(maska, np.rint(t - [x0, y0]).astype(np.int32), 1)
    tezina = maska.astype(np.float32) * neprozirnost
    a = np.clip(transformisano[:, :, 3] * tezina, 0, 1)
    boja = transformisano[:, :, :3] * tezina[:, :, None]
    pozadina = arena[y0:y1, x0:x1].astype(np.float32)
    spoj = boja + pozadina * (1 - a[:, :, None])
    rezultat = arena.copy()
    rezultat[y0:y1, x0:x1] = np.clip(np.rint(spoj), 0, 255).astype(np.uint8)
    return rezultat

