# Projekcija slike i homografija – nadogradnja

Predmet: Obrada medicinskih slika  
Autori projekta: Ensar Čehajić, Ajdin Herčinović i Edin Hodžić.

Ovo je nadogradnja postojeće Tkinter aplikacije. Izvorna slika arene i logotipi ostaju u vašem postojećem direktoriju Slike; ovaj paket ih ne zamjenjuje.

## Pokretanje na Windowsu

U direktoriju Slike, uz app.py i homografija.py:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Ako već imate aktivnu instalaciju iz prve verzije, dovoljan je posljednji red.

## Kako koristiti

1. Učitajte arenu i jednu ili više slika logotipa.
2. Pokrenite preslikavanje i odaberite metodu:
   - **OpenCV** – proračun pomoću getPerspectiveTransform;
   - **NumPy (DLT/SVD)** – vlastita normalizovana DLT implementacija.
3. Odaberite neprozirnost (100% = potpuno neproziran RGB sadržaj; PNG alpha kanal se uvijek uzima u obzir).
4. Pokrenite slikanje i kliknite četiri ugla odgovarajuća uglovima izvornog logotipa: gornji lijevi, gornji desni, donji desni, donji lijevi (GL → GD → DD → DL). Brojevi uz tačke pokazuju redoslijed. Za namjernu rotaciju odaberite odgovarajući početni ugao; aplikacija ne može sama znati željenu orijentaciju logotipa.
5. Kliknite **ANALIZA H** kako biste vidjeli posljednje dvije matrice H, parove tačaka i RMS greške u pikselima. Dugme Kopiraj podatke kopira izvještaj kao tekst.
6. Dodajte druge logotipe, poništite zadnju promjenu ili sačuvajte rezultat.

Zoom i pomjeranje su zadržani. Transformacija se obavlja u punoj rezoluciji arene.

## Struktura koda

- app.py – korisničko sučelje i upravljanje stanjem, tačkama i historijom.
- homografija.py – validacija, normalizovani DLT/SVD, OpenCV poređenje, reprojekcija, perspektivna transformacija i kompozicija.
- test_homografija.py – automatizovani testovi bez grafičkog sučelja.
- requirements.txt – potrebne biblioteke.

## Matematički princip

Homografija mapira homogene koordinate izvora p = (x, y, 1) na cilj q ~ H p. Matrica ima devet elemenata, ali je određena do nenultog skalarnog faktora, pa ima osam stepeni slobode. Četiri para tačaka obezbjeđuju osam linearnih uslova.

Vlastita metoda normalizuje obje konfiguracije tačaka (centroid u ishodištu, srednja udaljenost sqrt(2)), sastavlja sistem A h = 0, određuje nul-prostor pomoću SVD-a i denormalizuje matricu. Zatim se izvodi poređenje s OpenCV matricom. H se normalizuje tako da je h33 = 1 ako je to numerički moguće.

RMS reprojekcijska greška = sqrt(mean(||p_pred - p_cilj||^2)). Greška četiri ugla provjerava numeričko podudaranje s ulaznim tačkama; ne dokazuje fizičku tačnost. Dodatno se poredi preslikavanje 25 tačaka ravnomjerne mreže unutar logotipa prema dvjema metodama.

Za kompoziciju: alpha i premultiplicirana boja logotipa se zajedno transformišu istom matricom. Konačna vrijednost piksela je C_premult + (1-alpha)*C_arena, uz globalnu neprozirnost i ograničenje na odabrani četverougao. Obrada samo pravougaonog ROI-ja smanjuje memorijski trošak; koordinatni pomak ROI-ja ulazi u matricu transformacije.

## Testiranje

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_homografija
```

Provjereno s Python 3.12.10, OpenCV 5.1.0 i NumPy 2.5.5:
- 10/10 sintetičkih testova: identitet, translacija, poznata projektivna transformacija, neispravne tačke, neproziran logo, globalna neprozirnost, PNG alpha kanal, premultiplikacija rubova, očuvanje piksela izvan poligona, Unicode putanja.
- Dodatno: programska provjera tri preslikavanja i tri poništavanja sa stvarnim datotekama bazen.jpg, Ajdin.png, Ensar.png, Edin.png uz simulirane GUI kontrole. RMS razlika mreže 5×5 za te primjere bila je reda 10^-13 px.
- Interaktivni GUI treba provjeriti na korisničkom računaru: Tkinter nije mogao inicijalizirati Tcl u testnom sandbox okruženju. Ovo nije tvrdnja da GUI ne radi na normalnoj Windows instalaciji.

## Ograničenja

- Odabrani četverougao mora biti konveksan, s uglovima u ispravnom smjeru.
- Tačke se biraju ručno. Kvalitet zavisi od preciznosti označavanja.
- Minimalne geometrijske granice (stranica 2 px, površina 16 px², prag sinusa ugla 0,01) su praktični heuristički pragovi, a ne univerzalni matematički uslovi.
- Nema automatske segmentacije objekata pred logotipom ili praćenja videa.
- Homografija modeluje ravne površine; ne predstavlja univerzalni model deformacija.
- Smanjenje crnih rubova odnosi se na artefakte kompozicije/interpolacije, ne na crne piksele koji su stvarni dio logotipa.

## Git

Prije commita pregledajte git status. Nemojte dodavati .venv, __pycache__ i privremene rezultate.
Preporuka: napravite zasebnu granu, testirajte i potom otvorite pull request.

