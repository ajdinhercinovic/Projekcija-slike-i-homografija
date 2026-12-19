# Projekcija slike i homografija

**Univerzitet u Tuzli – Fakultet elektrotehnike**  
Predmet: Obrada medicinskih slika  
Autori: Ensar Čehajić, Ajdin Herčinović i Edin Hodžić

Desktop aplikacija za perspektivno preslikavanje ravnih grafičkih elemenata na sliku sportske arene pomoću homografije. Projekat demonstrira matematički model projektivne transformacije, implementaciju vlastitog normalizovanog DLT/SVD algoritma i poređenje s OpenCV metodom.

![Rezultat preslikavanja tri grafičke oznake na plivački bazen](Dokumentacija/LaTeX/figures/rezultat.jpg)

*Izvezeni rezultat aplikacije na AI-generisanoj ulaznoj slici bazena.*

## Funkcionalnosti

- Učitavanje arene i više logotipa (RGB ili PNG s alpha kanalom).
- Ručni odabir i validacija četiri odgovarajuća ugla.
- Izbor metode: OpenCV ili vlastita NumPy implementacija DLT/SVD.
- Perspektivna transformacija, bilinearna interpolacija i kompozicija s premultipliciranim alpha kanalom.
- Zoom, pomjeranje, neprozirnost i poništavanje posljednjeg preslikavanja.
- Prikaz obje matrice homografije, RMS reprojekcijskih grešaka i poređenja na mreži 5 × 5.
- Čuvanje rezultata u punoj rezoluciji arene.

## Pokretanje na Windowsu

Potrebni su Python (testirano na verziji 3.12.10) i Git.

```powershell
git clone https://github.com/ajdinhercinovic/Projekcija-slike-i-homografija.git
cd Projekcija-slike-i-homografija\Slike
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Za praktičnu demonstraciju odaberite `bazen.png` i tri datoteke `01_Hercinovic.png`, `02_Hodzic.png`, `03_Cehajic.png`. U radnoj površini pokrenite slikanje i kliknite uglove u redoslijedu **gornji lijevi → gornji desni → donji desni → donji lijevi**. U ponudi **ANALIZA H** mogu se pregledati numerički rezultati.

## Testiranje

Iz direktorija `Slike`:

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_homografija
```

Svih 10 automatizovanih testova je prošlo. U dva reproducibilna eksperimenta razlika između dvije metode na mreži 5 × 5 iznosila je približno 10⁻¹³ px. To pokazuje numeričku podudarnost metoda u ispitivanim konfiguracijama, a ne fizičku tačnost projekcije.

## Izrada izvršne datoteke (.exe)

Iz direktorija `Slike`:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --clean ProjekcijaSlike.spec
```

Izvršna datoteka se nalazi u `dist/ProjekcijaSlike.exe`. Build nije verzioniran u Gitu; po potrebi se može distribuirati kao GitHub Release.

## Dokumentacija

- [Seminarski rad – PDF](Dokumentacija/Seminarski_Projekcija_slike_i_homografija.pdf)
- [Izvorni LaTeX dokument](Dokumentacija/LaTeX/main.tex)
- [Upute za kompajliranje LaTeX-a](Dokumentacija/LaTeX/README.txt)
- [Detaljnija tehnička dokumentacija aplikacije](Slike/README.md)

Struktura:

```text
Slike/
  app.py                 Tkinter korisničko sučelje
  homografija.py         Matematički model i kompozicija
  test_homografija.py    Automatizovani testovi
  requirements.txt       Zavisnosti
  ProjekcijaSlike.spec   PyInstaller konfiguracija
  *.png, *.jpg           Primjeri ulaznih slika
Dokumentacija/
  Seminarski_Projekcija_slike_i_homografija.pdf
  LaTeX/
    main.tex
    figures/
```

Aplikacija demonstrira geometrijsku obradu digitalnih slika. Trenutno koristi statične slike, ručni izbor tačaka i pretpostavku ravne površine; nije klinički alat.
