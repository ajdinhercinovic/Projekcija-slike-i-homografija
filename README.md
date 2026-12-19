# Projekcija slike i homografija

**Univerzitet u Tuzli – Fakultet elektrotehnike**  
Predmet: Obrada medicinskih slika  
Autori: Ensar Ćehajić, Ajdin Herčinović i Edin Hodžić

## Upute za pregled projekta

### 1. Seminarski rad

- [Seminarski rad (PDF)](Dokumentacija/Seminarski_Projekcija_slike_i_homografija.pdf) – teorijske osnove, implementacija, rezultati testiranja i zaključak.
- [Izvorni LaTeX dokument](Dokumentacija/LaTeX/main.tex).

### 2. Pokretanje aplikacije

1. Raspakujte predajnu ZIP arhivu.
2. Otvorite direktorij `Slike/dist/`.
3. Pokrenite `ProjekcijaSlike.exe` dvostrukim klikom.

Za pokretanje gotove aplikacije na Windowsu **nije potrebna instalacija Pythona ili Gita**. Izvršna datoteka isporučuje se u predajnoj ZIP arhivi, a ne u Git repozitoriju.

### 3. Demonstracija preslikavanja

U direktoriju `Slike/` nalaze se primjeri za testiranje:

- [bazen.png](Slike/bazen.png) – slika plivačkog bazena;
- [01_Hercinovic.png](Slike/01_Hercinovic.png), [02_Hodzic.png](Slike/02_Hodzic.png) i [03_Cehajic.png](Slike/03_Cehajic.png) – oznake plivača.

U aplikaciji:

1. Učitajte sliku bazena i sve tri grafičke oznake.
2. Kliknite **POKRENI PRESLIKAVANJE**.
3. Odaberite željenu oznaku i metodu (OpenCV ili NumPy DLT/SVD).
4. Kliknite **POKRENI SLIKANJE** i odaberite četiri ugla područja u redoslijedu: **gornji lijevi → gornji desni → donji desni → donji lijevi**.
5. Kliknite **ANALIZA H** za prikaz matrica homografije i numeričkih grešaka.
6. Ponovite postupak za preostale oznake i kliknite **SAČUVAJ REZULTAT**.

### 4. Primjer rezultata

![Završni rezultat projekcije tri oznake plivača](Dokumentacija/LaTeX/figures/rezultat.jpg)

*Rezultat preslikavanja na AI-generisanu sliku bazena.*

### 5. Pregled izvornog koda

| Datoteka | Sadržaj |
| --- | --- |
| [app.py](Slike/app.py) | Grafičko sučelje i upravljanje preslikavanjem |
| [homografija.py](Slike/homografija.py) | Proračun homografije, perspektivna transformacija i kompozicija slike |
| [test_homografija.py](Slike/test_homografija.py) | Automatizovani testovi matematičkog modela i obrade slike |

Detaljni rezultati testiranja i poređenje metoda OpenCV i DLT/SVD nalaze se u seminarskom radu.
