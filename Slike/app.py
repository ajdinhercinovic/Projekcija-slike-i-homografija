import os
import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox
from homografija import (
    ucitaj_sliku, sacuvaj_sliku, validiraj_cetverougao,
    izracunaj_homografije, preslikaj_logo,
)


# Pretvaranje OpenCV (BGR) slike u Tkinter PhotoImage bez dodatnih biblioteka
def cv_u_tk_sliku(img_bgr):
    uspjeh, buffer = cv2.imencode(".png", img_bgr)
    if not uspjeh:
        return None
    return tk.PhotoImage(data=buffer.tobytes())


# --- RADNI PROZOR SA BOČNIM MENIJEM ---
class RadnaPovrsina:
    def __init__(self, parent, putanja_arene, putanje_loga):
        self.parent = parent
        self.putanja_arene = putanja_arene
        self.putanje_loga = putanje_loga

        self.originalna_arena = ucitaj_sliku(putanja_arene)
        if self.originalna_arena is None:
            messagebox.showerror("Greška", "Nije moguće učitati sliku arene.")
            return

        # Učitavanje validnih logotipa unaprijed za brzi prikaz i obradu
        self.logotipi = []
        neispravni = []
        for putanja in putanje_loga:
            img = ucitaj_sliku(putanja, logo=True)
            if img is not None:
                self.logotipi.append({
                    "naziv": os.path.basename(putanja),
                    "putanja": putanja,
                    "slika": img,
                    "postavljen": False,
                })
            else:
                neispravni.append(os.path.basename(putanja))

        if not self.logotipi:
            messagebox.showerror("Greška", "Nijedna slika logotipa nije ispravna.")
            return

        if neispravni:
            messagebox.showwarning("Upozorenje", "Preskočene neispravne slike:\n" + "\n".join(neispravni))
        self.trenutna_arena = self.originalna_arena.copy()
        self.historija_arena = []  # Za poništavanje zadnjeg koraka (Undo)

        self.pending_apply = None

        self.orig_H, self.orig_W = self.trenutna_arena.shape[:2]

        # Prilagodba veličine prikaza ekranu (obrada se i dalje radi u punoj rezoluciji)
        max_w = min(950, max(250, parent.winfo_screenwidth() - 350))
        max_h = min(680, max(250, parent.winfo_screenheight() - 175))
        faktor = min(1.0, max_w / self.orig_W, max_h / self.orig_H)
        self.disp_W = max(1, int(round(self.orig_W * faktor)))
        self.disp_H = max(1, int(round(self.orig_H * faktor)))

        # Stanje zuma i pomjeranja (Pan)
        self.zoom_scale = 1.0
        self.zoom_x1 = 0.0
        self.zoom_y1 = 0.0
        self.panning = False
        self.pan_start_x = 0
        self.pan_start_y = 0
        self.orig_pan_x1 = 0.0
        self.orig_pan_y1 = 0.0

        # Stanje slikanja / označavanja tačaka
        self.odabrani_indeks = 0
        self.aktivno_slikanje = False
        self.tacke = []
        self.mis_slika_poz = None
        self.shift_drzan = False

        # Reference na Tk slike (da ih garbage collector ne obriše)
        self.tk_slika_arene = None
        self.tk_slika_preview = None

        self.kreiraj_interfejs()
        self.osvjezi_listu_logotipa()
        self.odaberi_iz_liste_po_indeksu(0)
        self.osvjezi_prikaz_arene()

    def kreiraj_interfejs(self):
        self.prozor = tk.Toplevel(self.parent)
        self.prozor.title("Radna površina - Preslikavanje na teren")
        self.prozor.grab_set()
        self.prozor.protocol("WM_DELETE_WINDOW", self.zatvori_radnu_povrsinu)

        glavni_okvir = tk.Frame(self.prozor, bg="#1e1e1e")
        glavni_okvir.pack(fill=tk.BOTH, expand=True)

        # --- LIJEVI DIO: PLATNO (CANVAS) SA SLIKOM ARENE ---
        lijevi_okvir = tk.Frame(glavni_okvir, bg="#111111")
        lijevi_okvir.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.lbl_uputa = tk.Label(
            lijevi_okvir,
            text="Odaberi sliku u meniju desno i klikni 'POKRENI SLIKANJE' | Scroll = Zoom | Desni klik = Pomjeri",
            bg="#252526", fg="#f0f0f0", font=("Arial", 9, "bold"), pady=6
        )
        self.lbl_uputa.config(wraplength=max(300, self.disp_W))
        self.lbl_uputa.pack(fill=tk.X)

        # Parametri transformacije prije odabira tačaka.
        postavke = tk.Frame(lijevi_okvir, bg="#252526", padx=8, pady=3)
        postavke.pack(fill=tk.X, pady=(4, 0))
        tk.Label(postavke, text="Metoda:", bg="#252526", fg="white").pack(side=tk.LEFT)
        self.metoda_var = tk.StringVar(value="OpenCV")
        self.meni_metoda = tk.OptionMenu(postavke, self.metoda_var, "OpenCV", "NumPy (DLT/SVD)")
        self.meni_metoda.config(bg="#333333", fg="white", highlightthickness=0,
                                activebackground="#444444", activeforeground="white")
        self.meni_metoda.pack(side=tk.LEFT, padx=(3, 12))

        self.neprozirnost_var = tk.IntVar(value=100)
        self.lbl_neprozirnost = tk.Label(postavke, text="Neprozirnost: 100%", bg="#252526", fg="white")
        self.lbl_neprozirnost.pack(side=tk.LEFT)
        self.klizac = tk.Scale(postavke, from_=0, to=100, variable=self.neprozirnost_var,
                                showvalue=False, orient=tk.HORIZONTAL, length=105,
                                command=lambda v: self.lbl_neprozirnost.config(text=f"Neprozirnost: {int(float(v))}%"),
                                bg="#252526", fg="white", highlightthickness=0,
                                troughcolor="#555555")
        self.klizac.pack(side=tk.LEFT, padx=(3, 0))
        self.btn_homografija = tk.Button(postavke, text="ANALIZA H", state=tk.DISABLED,
                                        bg="#007acc", fg="white", command=self.prikazi_analizu)
        self.btn_homografija.pack(side=tk.RIGHT, padx=(8, 0))

        self.canvas = tk.Canvas(
            lijevi_okvir, width=self.disp_W, height=self.disp_H,
            bg="black", highlightthickness=1, highlightbackground="#444444"
        )
        self.canvas.pack(pady=(6, 0))
        self.canvas_img_id = self.canvas.create_image(0, 0, anchor=tk.NW)

        # --- DESNI DIO: BOČNI MENI (SIDEBAR) ---
        desni_meni = tk.Frame(glavni_okvir, width=290, bg="#252526", padx=12, pady=12)
        desni_meni.pack(side=tk.RIGHT, fill=tk.Y)
        desni_meni.pack_propagate(False)

        tk.Label(
            desni_meni, text="IZBOR SLIKE (LOGOTIPA)",
            bg="#252526", fg="white", font=("Arial", 10, "bold")
        ).pack(anchor=tk.W)

        # Lista učitanih logotipa
        okvir_lista = tk.Frame(desni_meni, bg="#252526")
        okvir_lista.pack(fill=tk.X, pady=(6, 10))

        scrollbar = tk.Scrollbar(okvir_lista, orient=tk.VERTICAL)
        self.lista_box = tk.Listbox(
            okvir_lista, height=7, yscrollcommand=scrollbar.set,
            bg="#333333", fg="white", selectbackground="#007acc",
            font=("Arial", 9), exportselection=False
        )
        scrollbar.config(command=self.lista_box.yview)
        self.lista_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.lista_box.bind("<<ListboxSelect>>", self.na_odabir_loga)

        # Pregled (Preview) odabranog logotipa
        tk.Label(
            desni_meni, text="PREGLED ODABRANE SLIKE:",
            bg="#252526", fg="#cccccc", font=("Arial", 8, "bold")
        ).pack(anchor=tk.W, pady=(4, 2))

        self.okvir_preview = tk.Frame(desni_meni, width=260, height=125, bg="#181818", relief=tk.SUNKEN, bd=1)
        self.okvir_preview.pack(pady=(0, 12))
        self.okvir_preview.pack_propagate(False)

        self.lbl_preview = tk.Label(self.okvir_preview, bg="#181818")
        self.lbl_preview.pack(expand=True)

        # Dugmad: POKRENI SLIKANJE i ODUSTANI
        self.btn_pokreni_slikanje = tk.Button(
            desni_meni, text="POKRENI SLIKANJE",
            font=("Arial", 10, "bold"), bg="#28a745", fg="white",
            pady=7, command=self.pokreni_slikanje
        )
        self.btn_pokreni_slikanje.pack(fill=tk.X, pady=(0, 6))

        self.btn_odustani = tk.Button(
            desni_meni, text="ODUSTANI",
            font=("Arial", 10, "bold"), bg="#dc3545", fg="white",
            pady=6, state=tk.DISABLED, command=self.odustani_slikanje
        )
        self.btn_odustani.pack(fill=tk.X, pady=(0, 12))

        # Statusna poruka
        self.lbl_status = tk.Label(
            desni_meni,
            text="Status: Spreman.\nOdaberi sliku i klikni Pokreni slikanje.",
            bg="#2d2d30", fg="#ffd700", font=("Arial", 8),
            justify=tk.LEFT, wraplength=255, padx=8, pady=8
        )
        self.lbl_status.pack(fill=tk.X, pady=(0, 12))

        # Razdjelnik
        tk.Frame(desni_meni, height=1, bg="#444444").pack(fill=tk.X, pady=6)

        # Dodatne kontrole: Poništi zadnji & Sačuvaj
        self.btn_undo = tk.Button(
            desni_meni, text="PONIŠTI ZADNJU SLIKU",
            font=("Arial", 9, "bold"), bg="#555555", fg="white",
            pady=5, state=tk.DISABLED, command=self.ponisti_zadnji
        )
        self.btn_undo.pack(fill=tk.X, pady=(6, 6))

        self.btn_sacuvaj = tk.Button(
            desni_meni, text="SAČUVAJ REZULTAT",
            font=("Arial", 10, "bold"), bg="#007acc", fg="white",
            pady=7, command=self.sacuvaj_rezultat
        )
        self.btn_sacuvaj.pack(fill=tk.X, pady=(4, 6))

        tk.Button(
            desni_meni, text="Zatvori radnu površinu",
            font=("Arial", 9), bg="#3a3a3a", fg="#dddddd",
            pady=4, command=self.zatvori_radnu_povrsinu
        ).pack(fill=tk.X, side=tk.BOTTOM)

        # Vezivanje događaja miša i tastature na platno
        self.canvas.bind("<Motion>", self.na_pomak_misa)
        self.canvas.bind("<Button-1>", self.na_lijevi_klik)
        self.canvas.bind("<ButtonPress-3>", self.na_desni_klik_dolje)
        self.canvas.bind("<B3-Motion>", self.na_desni_klik_povuci)
        self.canvas.bind("<ButtonRelease-3>", self.na_desni_klik_gore)
        self.canvas.bind("<MouseWheel>", self.na_scroll)
        self.canvas.bind("<Button-4>", self.na_scroll)
        self.canvas.bind("<Button-5>", self.na_scroll)

        self.prozor.bind("<KeyPress-Shift_L>", lambda e: self.postavi_shift(True))
        self.prozor.bind("<KeyPress-Shift_R>", lambda e: self.postavi_shift(True))
        self.prozor.bind("<KeyRelease-Shift_L>", lambda e: self.postavi_shift(False))
        self.prozor.bind("<KeyRelease-Shift_R>", lambda e: self.postavi_shift(False))
        self.prozor.bind("<Escape>", lambda e: self.odustani_slikanje())

    # --- UPRAVLJANJE LISTOM I PREGLEDOM LOGOTIPA ---
    def osvjezi_listu_logotipa(self):
        self.lista_box.delete(0, tk.END)
        for i, item in enumerate(self.logotipi):
            oznaka = "✓ " if item["postavljen"] else "   "
            self.lista_box.insert(tk.END, f"{oznaka}{i+1}. {item['naziv']}")

    def odaberi_iz_liste_po_indeksu(self, idx):
        if 0 <= idx < len(self.logotipi):
            self.lista_box.selection_clear(0, tk.END)
            self.lista_box.selection_set(idx)
            self.lista_box.activate(idx)
            self.odabrani_indeks = idx
            self.prikazi_preview_loga(idx)

    def na_odabir_loga(self, event):
        if self.aktivno_slikanje:
            return
        selekcija = self.lista_box.curselection()
        if selekcija:
            self.odabrani_indeks = selekcija[0]
            self.prikazi_preview_loga(self.odabrani_indeks)

    def prikazi_preview_loga(self, idx):
        logo_bgr = self.logotipi[idx]["slika"]
        lh, lw = logo_bgr.shape[:2]
        skala = min(245 / lw, 115 / lh)
        nw = max(1, int(round(lw * skala)))
        nh = max(1, int(round(lh * skala)))
        umanjeno = cv2.resize(logo_bgr, (nw, nh), interpolation=cv2.INTER_AREA)
        self.tk_slika_preview = cv_u_tk_sliku(umanjeno)
        self.lbl_preview.config(image=self.tk_slika_preview)

    # --- POKRETANJE I ODUSTAJANJE OD SLIKANJA ---
    def pokreni_slikanje(self):
        selekcija = self.lista_box.curselection()
        if not selekcija:
            messagebox.showwarning("Upozorenje", "Prvo odaberite sliku iz liste!")
            return

        self.odabrani_indeks = selekcija[0]
        self.aktivno_slikanje = True
        self.tacke = []

        # Zaključaj listu dok traje označavanje i aktiviraj dugme ODUSTANI
        self.lista_box.config(state=tk.DISABLED)
        self.meni_metoda.config(state=tk.DISABLED)
        self.klizac.config(state=tk.DISABLED)
        self.btn_pokreni_slikanje.config(state=tk.DISABLED)
        self.btn_odustani.config(state=tk.NORMAL)
        self.canvas.config(cursor="crosshair")

        naziv = self.logotipi[self.odabrani_indeks]["naziv"]
        self.lbl_status.config(
            text=f"AKTIVNO: '{naziv}'\nKlikni: 1 GL → 2 GD → 3 DD → 4 DL.\n(SHIFT = ravna linija, ODUSTANI = prekid)",
            fg="#7CFC00"
        )
        self.lbl_uputa.config(
            text=f"Postavljaš: {naziv} | 1 GL → 2 GD → 3 DD → 4 DL | SHIFT = ravna linija | Scroll = Zoom"
        )
        self.osvjezi_vektore()

    def odustani_slikanje(self):
        if not self.aktivno_slikanje:
            return
        if self.pending_apply is not None:
            self.prozor.after_cancel(self.pending_apply)
            self.pending_apply = None
        self.aktivno_slikanje = False
        self.tacke = []
        self.mis_slika_poz = None

        self.lista_box.config(state=tk.NORMAL)
        self.meni_metoda.config(state=tk.NORMAL)
        self.klizac.config(state=tk.NORMAL)
        self.btn_pokreni_slikanje.config(state=tk.NORMAL)
        self.btn_odustani.config(state=tk.DISABLED)
        self.canvas.config(cursor="")

        self.lbl_status.config(
            text="Odustali ste od postavljanja.\nOdaberite sliku i kliknite Pokreni slikanje.",
            fg="#ffd700"
        )
        self.lbl_uputa.config(
            text="Odaberi sliku u meniju desno i klikni 'POKRENI SLIKANJE' | Scroll = Zoom | Desni klik = Pomjeri"
        )
        self.osvjezi_vektore()

    # --- KOORDINATE, ZOOM I PAN ---
    def granice_isjecka(self):
        vw = self.orig_W / self.zoom_scale
        vh = self.orig_H / self.zoom_scale
        x1 = int(round(self.zoom_x1))
        y1 = int(round(self.zoom_y1))
        x2 = max(x1 + 1, min(self.orig_W, int(round(self.zoom_x1 + vw))))
        y2 = max(y1 + 1, min(self.orig_H, int(round(self.zoom_y1 + vh))))
        return x1, y1, x2, y2

    def ekran_u_sliku(self, ex, ey):
        x1, y1, x2, y2 = self.granice_isjecka()
        ix = x1 + (ex + 0.5) / self.disp_W * (x2 - x1) - 0.5
        iy = y1 + (ey + 0.5) / self.disp_H * (y2 - y1) - 0.5
        return ix, iy

    def slika_u_ekran(self, ix, iy):
        x1, y1, x2, y2 = self.granice_isjecka()
        ex = (ix - x1 + 0.5) / (x2 - x1) * self.disp_W - 0.5
        ey = (iy - y1 + 0.5) / (y2 - y1) * self.disp_H - 0.5
        return ex, ey

    def na_scroll(self, event):
        ix, iy = self.ekran_u_sliku(event.x, event.y)

        if (hasattr(event, "delta") and event.delta > 0) or getattr(event, "num", None) == 4:
            novi_scale = min(15.0, self.zoom_scale * 1.25)
        else:
            novi_scale = max(1.0, self.zoom_scale / 1.25)

        self.zoom_scale = novi_scale
        vw = self.orig_W / novi_scale
        vh = self.orig_H / novi_scale

        novi_x1 = ix - (event.x / self.disp_W) * vw
        novi_y1 = iy - (event.y / self.disp_H) * vh

        self.zoom_x1 = max(0.0, min(self.orig_W - vw, novi_x1))
        self.zoom_y1 = max(0.0, min(self.orig_H - vh, novi_y1))

        self.osvjezi_prikaz_arene()

    def na_desni_klik_dolje(self, event):
        self.panning = True
        self.pan_start_x = event.x
        self.pan_start_y = event.y
        self.orig_pan_x1 = self.zoom_x1
        self.orig_pan_y1 = self.zoom_y1

    def na_desni_klik_povuci(self, event):
        if not self.panning:
            return
        vw = self.orig_W / self.zoom_scale
        vh = self.orig_H / self.zoom_scale
        dx = (event.x - self.pan_start_x) / self.disp_W * vw
        dy = (event.y - self.pan_start_y) / self.disp_H * vh
        self.zoom_x1 = max(0.0, min(self.orig_W - vw, self.orig_pan_x1 - dx))
        self.zoom_y1 = max(0.0, min(self.orig_H - vh, self.orig_pan_y1 - dy))
        self.osvjezi_prikaz_arene()

    def na_desni_klik_gore(self, event):
        self.panning = False

    def postavi_shift(self, pritisnut):
        self.shift_drzan = pritisnut
        if self.aktivno_slikanje and self.mis_slika_poz is not None:
            ex, ey = self.slika_u_ekran(*self.mis_slika_poz)
            self.izracunaj_poziciju_misa(ex, ey, pritisnut)
            self.osvjezi_vektore()

    def izracunaj_poziciju_misa(self, ex, ey, shift_aktivan):
        ix, iy = self.ekran_u_sliku(ex, ey)
        if len(self.tacke) > 0 and shift_aktivan:
            prev_x, prev_y = self.tacke[-1]
            if abs(ix - prev_x) < abs(iy - prev_y):
                ix = prev_x
            else:
                iy = prev_y

        ix = int(round(max(0, min(self.orig_W - 1, ix))))
        iy = int(round(max(0, min(self.orig_H - 1, iy))))
        self.mis_slika_poz = (ix, iy)

    def na_pomak_misa(self, event):
        if not self.aktivno_slikanje:
            return
        shift_aktivan = bool(event.state & 0x0001) or self.shift_drzan
        self.izracunaj_poziciju_misa(event.x, event.y, shift_aktivan)
        self.osvjezi_vektore()

    def na_lijevi_klik(self, event):
        if not self.aktivno_slikanje or len(self.tacke) >= 4:
            return

        shift_aktivan = bool(event.state & 0x0001) or self.shift_drzan
        self.izracunaj_poziciju_misa(event.x, event.y, shift_aktivan)
        self.tacke.append([self.mis_slika_poz[0], self.mis_slika_poz[1]])
        self.osvjezi_vektore()

        if len(self.tacke) == 4:
            try:
                validiraj_cetverougao(self.tacke)
            except ValueError as greska:
                messagebox.showwarning("Neispravan odabir", str(greska), parent=self.prozor)
                self.tacke = []
                self.osvjezi_vektore()
                return
            self.osvjezi_vektore(zeleni_okvir=True)
            self.pending_apply = self.prozor.after(250, self.primijeni_logo_na_arenu)
        else:
            oznake = ("GL", "GD", "DD", "DL")
            n = len(self.tacke)
            self.lbl_status.config(text=f"Odabrano {n}/4 tačke.\nSljedeća: {n + 1} ({oznake[n]}).")

    # --- CRTANJE I PRESLIKAVANJE ---
    def osvjezi_prikaz_arene(self):
        x1, y1, x2, y2 = self.granice_isjecka()

        isjecak = self.trenutna_arena[y1:y2, x1:x2]
        interp = cv2.INTER_NEAREST if self.zoom_scale > 3.0 else cv2.INTER_LINEAR
        prikaz_bgr = cv2.resize(isjecak, (self.disp_W, self.disp_H), interpolation=interp)

        self.tk_slika_arene = cv_u_tk_sliku(prikaz_bgr)
        self.canvas.itemconfig(self.canvas_img_id, image=self.tk_slika_arene)
        self.osvjezi_vektore()

    def osvjezi_vektore(self, zeleni_okvir=False):
        self.canvas.delete("overlay")
        if not self.aktivno_slikanje:
            return

        ekran_tacke = [self.slika_u_ekran(tx, ty) for tx, ty in self.tacke]

        if zeleni_okvir and len(ekran_tacke) == 4:
            flat = [coord for pt in ekran_tacke for coord in pt]
            self.canvas.create_polygon(flat, outline="#00ff00", fill="", width=2, tags="overlay")
            return

        for i, (ex, ey) in enumerate(ekran_tacke):
            if i > 0:
                px, py = ekran_tacke[i - 1]
                self.canvas.create_line(px, py, ex, ey, fill="#ffff00", width=2, tags="overlay")
            self.canvas.create_oval(ex - 4, ey - 4, ex + 4, ey + 4, fill="#ff2222", outline="white", tags="overlay")
            self.canvas.create_text(ex + 12, ey - 12, text=str(i + 1), fill="#ffff00",
                                    font=("Arial", 12, "bold"), tags="overlay")

        if self.mis_slika_poz is not None:
            mx, my = self.slika_u_ekran(*self.mis_slika_poz)
            if 0 < len(ekran_tacke) < 4:
                lx, ly = ekran_tacke[-1]
                self.canvas.create_line(lx, ly, mx, my, fill="#ffff00", width=1, dash=(4, 2), tags="overlay")
            # Precizni nišan na kursoru
            self.canvas.create_line(mx - 9, my, mx + 9, my, fill="#00ffff", width=1, tags="overlay")
            self.canvas.create_line(mx, my - 9, mx, my + 9, fill="#00ffff", width=1, tags="overlay")

    def primijeni_logo_na_arenu(self):
        self.pending_apply = None
        if not self.aktivno_slikanje or len(self.tacke) != 4:
            return

        logo = self.logotipi[self.odabrani_indeks]["slika"]
        metoda = self.metoda_var.get()
        neprozirnost = self.neprozirnost_var.get() / 100.0
        try:
            analiza = izracunaj_homografije(logo, self.tacke, metoda)
            rezultat = preslikaj_logo(self.trenutna_arena, logo, analiza, neprozirnost)
        except (ValueError, cv2.error, np.linalg.LinAlgError) as greska:
            self.tacke = []
            self.osvjezi_vektore()
            self.lbl_status.config(text="Transformacija nije izvršena.\nOdaberite tačke ponovo.", fg="#ffd700")
            messagebox.showwarning("Transformacija nije uspjela", str(greska), parent=self.prozor)
            return

        # Historija se ažurira samo nakon uspješne transformacije.
        self.historija_arena.append((self.trenutna_arena, self.odabrani_indeks, analiza, neprozirnost))
        self.trenutna_arena = rezultat
        self.logotipi[self.odabrani_indeks]["postavljen"] = True
        self.aktivno_slikanje = False
        self.tacke = []
        self.mis_slika_poz = None

        self.lista_box.config(state=tk.NORMAL)
        self.meni_metoda.config(state=tk.NORMAL)
        self.klizac.config(state=tk.NORMAL)
        self.btn_pokreni_slikanje.config(state=tk.NORMAL)
        self.btn_odustani.config(state=tk.DISABLED)
        self.btn_undo.config(state=tk.NORMAL)
        self.btn_homografija.config(state=tk.NORMAL)
        self.canvas.config(cursor="")
        self.osvjezi_listu_logotipa()
        self.odaberi_iz_liste_po_indeksu(self.odabrani_indeks)
        self.lbl_status.config(
            text=f"Slika uspješno postavljena!\nMetoda: {metoda}\nKlikni ANALIZA H za matrice i greške.",
            fg="#00ff88"
        )
        self.lbl_uputa.config(
            text="Odaberi sliku u meniju desno i klikni 'POKRENI SLIKANJE' | Scroll = Zoom | Desni klik = Pomjeri"
        )
        self.osvjezi_prikaz_arene()

    def prikazi_analizu(self):
        if not self.historija_arena:
            return
        _, idx, a, neprozirnost = self.historija_arena[-1]
        naziv = self.logotipi[idx]["naziv"]
        tekst = (
            f"Logo: {naziv}\nOdabrana metoda: {a.metoda}\nNeprozirnost: {neprozirnost:.0%}\n\n"
            "Parovi tačaka (x, y) u pikselima:\n"
            + "\n".join(f"{i+1}. {tuple(src)} → {tuple(dst)}"
                        for i, (src, dst) in enumerate(zip(a.izvor.tolist(), a.cilj.tolist())))
            + "\n\nH (OpenCV):\n" + np.array2string(a.H_opencv, precision=9)
            + "\n\nH (NumPy, normalizovani DLT/SVD):\n"
            + np.array2string(a.H_numpy, precision=9)
            + f"\n\nRMS reprojekcijska greška uglova (OpenCV): {a.greska_opencv:.6e} px"
            + f"\nRMS reprojekcijska greška uglova (NumPy):   {a.greska_numpy:.6e} px"
            + f"\nRMS razlika preslikavanja mreže 5×5:        {a.razlika_mreze:.6e} px"
            + "\n\nGreška uglova provjerava podudarnost s odabranim tačkama;"
              "\nne mjeri fizičku tačnost položaja logotipa na stvarnom terenu."
        )
        prozor = tk.Toplevel(self.prozor)
        prozor.title("Analiza homografije")
        prozor.transient(self.prozor)
        prozor.geometry("750x510")
        prozor.grab_set()
        okvir = tk.Frame(prozor)
        okvir.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        polje = tk.Text(okvir, wrap=tk.NONE, font=("Consolas", 10))
        traka = tk.Scrollbar(okvir, orient=tk.VERTICAL, command=polje.yview)
        polje.config(yscrollcommand=traka.set)
        traka.pack(side=tk.RIGHT, fill=tk.Y)
        polje.pack(fill=tk.BOTH, expand=True)
        polje.insert("1.0", tekst)
        polje.config(state=tk.DISABLED)

        def kopiraj():
            prozor.clipboard_clear()
            prozor.clipboard_append(tekst)
        def zatvori():
            prozor.destroy()
            if self.prozor.winfo_exists():
                self.prozor.grab_set()
        prozor.protocol("WM_DELETE_WINDOW", zatvori)
        tk.Button(prozor, text="Kopiraj podatke", command=kopiraj).pack(side=tk.LEFT, padx=12, pady=(0, 12))
        tk.Button(prozor, text="Zatvori", command=zatvori).pack(side=tk.RIGHT, padx=12, pady=(0, 12))

    def zatvori_radnu_povrsinu(self):
        if self.pending_apply is not None:
            self.prozor.after_cancel(self.pending_apply)
            self.pending_apply = None
        self.prozor.destroy()

    def ponisti_zadnji(self):
        if not self.historija_arena or self.aktivno_slikanje:
            return
        prethodna_slika, zadnji_idx, _, _ = self.historija_arena.pop()
        self.trenutna_arena = prethodna_slika

        # Provjeri da li je taj logo još negdje postavljen u historiji
        jos_postoji = any(idx == zadnji_idx for _, idx, _, _ in self.historija_arena)
        self.logotipi[zadnji_idx]["postavljen"] = jos_postoji

        self.osvjezi_listu_logotipa()
        self.odaberi_iz_liste_po_indeksu(self.odabrani_indeks)
        self.osvjezi_prikaz_arene()

        if not self.historija_arena:
            self.btn_undo.config(state=tk.DISABLED)
            self.btn_homografija.config(state=tk.DISABLED)

        self.lbl_status.config(text="Poništena zadnja postavljena slika.", fg="#ffd700")

    def sacuvaj_rezultat(self):
        putanja_spasavanja = filedialog.asksaveasfilename(
            defaultextension=".jpg",
            initialfile="rezultat_vise_slika.jpg",
            filetypes=[("JPEG slika", "*.jpg"), ("PNG slika", "*.png")]
        )
        if putanja_spasavanja:
            try:
                sacuvaj_sliku(putanja_spasavanja, self.trenutna_arena)
            except (ValueError, OSError, cv2.error) as greska:
                messagebox.showerror("Greška pri čuvanju", str(greska), parent=self.prozor)
                return
            messagebox.showinfo("Sačuvano", f"Slika je uspješno sačuvana kao:\n{putanja_spasavanja}")


# --- POČETNI GUI MENI ---
class Aplikacija:
    def __init__(self, root):
        self.root = root
        self.root.title("Multi-Logo Preslikavanje na Teren")
        self.root.geometry("450x280")
        self.root.eval('tk::PlaceWindow . center')

        self.putanja_arene = ""
        self.putanje_loga = []

        tk.Label(root, text="1. Učitajte sliku terena/arene:", font=("Arial", 10, "bold")).pack(pady=(10, 0))
        self.btn_arena = tk.Button(root, text="Odaberi sliku terena", command=self.odaberi_arenu)
        self.btn_arena.pack(pady=5)
        self.lbl_arena = tk.Label(root, text="Nije odabrano", fg="gray")
        self.lbl_arena.pack()

        tk.Label(root, text="2. Učitajte slike logotipa (odaberite više slika odjednom):", font=("Arial", 10, "bold")).pack(pady=(10, 0))
        self.btn_logo = tk.Button(root, text="Odaberi slike logotipa", command=self.odaberi_logo)
        self.btn_logo.pack(pady=5)
        self.lbl_logo = tk.Label(root, text="Nije odabrano", fg="gray")
        self.lbl_logo.pack()

        okvir_dugmad = tk.Frame(root)
        okvir_dugmad.pack(pady=20)

        self.btn_start = tk.Button(
            okvir_dugmad, text="POKRENI PRESLIKAVANJE",
            font=("Arial", 10, "bold"), bg="green", fg="white", command=self.pokreni
        )
        self.btn_start.pack(side=tk.LEFT, padx=5)

        self.btn_reset = tk.Button(
            okvir_dugmad, text="RESETUJ SVE",
            font=("Arial", 10, "bold"), bg="red", fg="white", command=self.resetuj_sve
        )
        self.btn_reset.pack(side=tk.LEFT, padx=5)

    def odaberi_arenu(self):
        putanja = filedialog.askopenfilename(filetypes=[("Slike", "*.jpg *.jpeg *.png")])
        if putanja:
            self.putanja_arene = putanja
            self.lbl_arena.config(text=os.path.basename(putanja), fg="green")

    def odaberi_logo(self):
        putanje = filedialog.askopenfilenames(filetypes=[("Slike", "*.jpg *.jpeg *.png")])
        if putanje:
            self.putanje_loga = list(putanje)
            self.lbl_logo.config(text=f"Odabrano logotipa: {len(self.putanje_loga)}", fg="green")

    def resetuj_sve(self):
        self.putanja_arene = ""
        self.putanje_loga = []
        self.lbl_arena.config(text="Nije odabrano", fg="gray")
        self.lbl_logo.config(text="Nije odabrano", fg="gray")

    def pokreni(self):
        if not self.putanja_arene or not self.putanje_loga:
            messagebox.showwarning("Upozorenje", "Molimo vas da prvo učitate teren i barem jedan logotip!")
            return
        RadnaPovrsina(self.root, self.putanja_arene, self.putanje_loga)


if __name__ == "__main__":
    root = tk.Tk()
    app = Aplikacija(root)
    root.mainloop()