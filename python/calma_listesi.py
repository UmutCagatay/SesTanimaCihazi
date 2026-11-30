"""Telefondan calinacak cihaz kayit listesi (Faz 3 - cihaz verisi, Dokuman v2.14).

Kullanim:  python calma_listesi.py test      (Oturum 1: cihaz test kumesi)
           python calma_listesi.py deneme    (uctan uca deneme: egitim tarafi, 2+2+2 klip)
           python calma_listesi.py egitim    (Oturum 2 - secim sayilari Oturum 2 oncesi kesinlesir)
Cikti (depo DISI, kisisel):  Kayitlar\\calma_listeleri\\liste_<kume>.wav  (48 kHz, telefona atilir)
                             Kayitlar\\calma_listeleri\\liste_<kume>.csv  (zaman cizelgesi -> etiketle.py)

Neden boyle:
 - Klipler hazirla.py'nin AYNI egitim/test bolmesinden secilir (bolum()) -> test tarafi klipler
   yalniz cihaz test kumesine, egitim tarafi klipler yalniz cihaz egitimine girer (sizinti yok).
 - Basta ve sonda bir ISARET sesi (500 -> 4000 Hz kayan ton, "klaket"): etiketle.py kayitta bunu bulur,
   cizelgedeki her klibin kaydin hangi saniyesine dustugunu hesaplar (sondaki isaret saat kaymasini olcer).
 - Seviye: her klibin en yuksek 1 sn'lik penceresinin RMS'i ayni (-20 dBFS), tepe en fazla -1 dBFS.
   Son seviyeyi telefonun ses ayari belirler.
 - Klip sonrasi 6 sn sessizlik: uyari bitis kurali sesi ~4 sn uzatabilir, sonraki klibe tasmasin.
 - Kapi: yalniz gercek kapi klipleri (ESC-50 door_wood_knock + FSD50K'da basliginda "door" gecenler).
 - Kendi kayitlarimiz (Kayitlar\\noise_floor) listeye girmez.
 - v2.16: ARKA PLAN klipleri de telefondan calinir (ESC-50 ev sesleri, tarafini izler). Hedef sesler hep
   telefondan, arka plan hic telefondan gelmezse model "telefon sesi = hedef ses" kisayolunu ogrenebilir.
   Test listesinde bu kisayolu OLCMEK icin, egitim listesinde KIRMAK icin. Kategoriler sirayla donulur
   (cesitlilik), ayni kaynak kayittan ikinci klip alinmaz.
"""
import csv, sys, zlib
from pathlib import Path
import numpy as np, soundfile as sf, soxr
from scipy.signal import chirp

import hazirla as H

FS, FS_CIKIS = H.FS, 48000
KLASOR = H.TASARIM / "Kayitlar" / "calma_listeleri"

# kume -> sinif -> (bolum, en_fazla_klip (None = hepsi), en_uzun_sn)
SECIM = {
    "test":   {"alarm": ("test", None, 20), "kapi_zili": ("test", None, 12), "kapi_calma": ("test", 10, 6),
               "arka_plan": ("test", 20, 5)},
    "deneme": {"alarm": ("train", 2, 12), "kapi_zili": ("train", 2, 8), "kapi_calma": ("train", 2, 5)},
    # egitim: sayilar Oturum 2 oncesi kesinlesir (arka plan hedef seslerin toplamina yakin olmali)
    "egitim": {"alarm": ("train", None, 20), "kapi_zili": ("train", 40, 12), "kapi_calma": ("train", 20, 6),
               "arka_plan": ("train", 60, 5)},
}
SIRA = ["alarm", "kapi_zili", "kapi_calma", "arka_plan"]
KURULUM_SN, ISARET_SONRA_SN, ARA_SN, SON_SN = 10.0, 4.0, 6.0, 5.0
HEDEF_RMS_DB, TEPE_DB = -20.0, -1.0
AKTIF_DB = 20          # klip icinde en yuksek 10 ms cerceveden en fazla bu kadar dusuk = "ses var"

def isaret(fs=FS):
    """Klaket: 0,6 sn, 500 -> 4000 Hz dogrusal kayan ton, -6 dBFS, uclar yumusak (etiketle.py ayni sablonu kullanir)."""
    t = np.arange(int(0.6 * fs)) / fs
    x = chirp(t, 500, t[-1], 4000) * 10 ** (-6 / 20)
    k = int(0.02 * fs); pen = np.ones(len(t)); pen[:k] = np.hanning(2 * k)[:k]; pen[-k:] = np.hanning(2 * k)[k:]
    return (x * pen).astype(np.float32)

def cerceve_db(x, n=FS // 100):
    m = len(x) // n
    r = np.sqrt(np.mean(x[:m * n].reshape(m, n) ** 2, axis=1)) + 1e-9
    return 20 * np.log10(r), n

def hazirla_klip(x, en_uzun):
    """Bas/son sessizligi kirp, en_uzun sn ile sinirla, seviyeyi esitle, aktif araliklari bul."""
    db, n = cerceve_db(x)
    ust = db.max()
    ses = np.where(db >= ust - 25)[0]
    bas = max(0, ses[0] * n - FS // 10); son = min(len(x), (ses[-1] + 1) * n + 3 * FS // 10)
    x = x[bas:son][: int(en_uzun * FS)].copy()
    k = FS // 100                                   # 10 ms yumusak giris/cikis
    x[:k] *= np.linspace(0, 1, k); x[-5 * k:] *= np.linspace(1, 0, 5 * k)
    p = min(FS, len(x))
    rms = max(np.sqrt(np.mean(x[i:i + p] ** 2)) for i in range(0, len(x) - p + 1, FS // 10))
    x *= 10 ** (HEDEF_RMS_DB / 20) / (rms + 1e-9)
    if np.max(np.abs(x)) > 10 ** (TEPE_DB / 20):
        x *= 10 ** (TEPE_DB / 20) / np.max(np.abs(x))
    db, n = cerceve_db(x)                           # aktif araliklar (0,3 sn'den kisa bosluklar birlesir)
    akt = db >= db.max() - AKTIF_DB
    ara, i = [], 0
    while i < len(akt):
        if akt[i]:
            j = i
            while j < len(akt) and akt[j]: j += 1
            a, b = i * n / FS, j * n / FS
            if ara and a - ara[-1][1] < 0.3: ara[-1][1] = b
            else: ara.append([a, b])
            i = j
        else: i += 1
    return x.astype(np.float32), ara

def kapi_kelimeli():
    """FSD50K kapi kliplerinden basliginda/etiketinde kapi gecenler (Veri\\kapi_kontrol.csv)."""
    s = set()
    for r in csv.DictReader(open(H.VERI / "kapi_kontrol.csv", encoding="utf-8-sig"), delimiter=";"):
        if r["kapi_kelimesi"].strip().lower() == "evet": s.add(r["id"])
    return s

def esc50_kategori():
    """ESC-50 dosya adi -> kategori (arka planda kategorileri sirayla donmek icin)."""
    return {r["filename"]: r["category"] for r in
            csv.DictReader(open(H.VERI / "ESC-50-master" / "meta" / "esc50.csv", encoding="utf-8"))}

def kategoriye_yay(l, adet):
    """Arka plan: kategorileri sirayla don (her turda her kategoriden bir klip), ayni kaynak kayit bir kez."""
    kat = esc50_kategori()
    gruplar = {}
    for p, a in l: gruplar.setdefault(kat.get(p.name, "?"), []).append((p, a))
    sira, gorulen = [], set()
    while any(gruplar.values()) and len(sira) < adet:
        for k in sorted(gruplar):
            while gruplar[k]:
                p, a = gruplar[k].pop(0)
                if a not in gorulen:
                    gorulen.add(a); sira.append((p, a)); break
            if len(sira) >= adet: break
    return sira

def sec(kume):
    kapi_ok = kapi_kelimeli()
    adaylar = {s: [] for s in SIRA}
    for p, sinif, anahtar, kendi in H.kaynaklari_topla():
        if kendi or sinif not in SECIM[kume]: continue
        if H.bolum(anahtar, sinif) != SECIM[kume][sinif][0]: continue
        if sinif == "kapi_calma" and "ESC-50" not in str(p) and p.stem not in kapi_ok: continue
        if sinif == "arka_plan" and "ESC-50" not in str(p): continue      # arka plan: yalniz ESC-50 ev sesleri
        adaylar[sinif].append((p, anahtar))
    secilen = []
    for s in SIRA:
        if s not in SECIM[kume]: continue
        _, adet, en_uzun = SECIM[kume][s]
        l = sorted(adaylar[s], key=lambda t: zlib.crc32(t[0].name.encode()))   # sabit, tekrarlanabilir sira
        if s == "arka_plan": l = kategoriye_yay(l, adet)
        elif adet: l = l[:adet]
        secilen += [(s, p, a, en_uzun) for p, a in l]
    return secilen

def main():
    kume = sys.argv[1] if len(sys.argv) > 1 else ""
    if kume not in SECIM: raise SystemExit("Kullanim: python calma_listesi.py test|deneme|egitim")
    KLASOR.mkdir(parents=True, exist_ok=True)
    secilen = sec(kume)
    rng = np.random.default_rng(1)
    rng.shuffle(secilen)                      # siniflar karisik sirada (sabit tohum -> her seferinde ayni)
    parca, sat = [], []
    t = 0.0
    def ekle(x):
        nonlocal t
        parca.append(x); t += len(x) / FS
    def sessiz(sn): ekle(np.zeros(int(sn * FS), np.float32))
    sessiz(KURULUM_SN)
    m = isaret(); sat.append(dict(no=0, sinif="isaret", bas=t, bit=t + len(m) / FS, kaynak="baslangic", bolum="", dosya="", aktif="")); ekle(m)
    sessiz(ISARET_SONRA_SN)
    for i, (s, p, anahtar, en_uzun) in enumerate(secilen, 1):
        x, ara = hazirla_klip(H.oku_16k(p), en_uzun)
        sat.append(dict(no=i, sinif=s, bas=round(t, 4), bit=round(t + len(x) / FS, 4), kaynak=anahtar,
                        bolum=SECIM[kume][s][0], dosya=str(p.relative_to(H.VERI)),
                        aktif="|".join(f"{a:.2f}-{b:.2f}" for a, b in ara)))
        ekle(x); sessiz(ARA_SN)
    m = isaret(); sat.append(dict(no=len(secilen) + 1, sinif="isaret", bas=round(t, 4), bit=round(t + len(m) / FS, 4), kaynak="bitis", bolum="", dosya="", aktif="")); ekle(m)
    sessiz(SON_SN)
    y = np.concatenate(parca)
    y48 = soxr.resample(y, FS, FS_CIKIS, quality="HQ")
    wav, cz = KLASOR / f"liste_{kume}.wav", KLASOR / f"liste_{kume}.csv"
    sf.write(str(wav), np.clip(y48, -1, 1), FS_CIKIS, subtype="PCM_16")
    with open(cz, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sat[0])); w.writeheader(); w.writerows(sat)
    say = {s: sum(1 for r in sat if r["sinif"] == s) for s in SIRA}
    kat = esc50_kategori()
    arka = [kat.get(Path(r["dosya"]).name, "?") for r in sat if r["sinif"] == "arka_plan"]
    if arka: print("  arka plan kategorileri:", ", ".join(f"{k} {arka.count(k)}" for k in sorted(set(arka))))
    sure = {s: sum(r["bit"] - r["bas"] for r in sat if r["sinif"] == s) for s in SIRA}
    print(f"{wav}\n{cz}\nToplam {t / 60:.1f} dk  ->  kaydet.py suresi en az {int(t + 30)} sn")
    for s in SIRA: print(f"  {s:11s} {say[s]:3d} klip  {sure[s]:6.1f} sn ses")

if __name__ == "__main__":
    main()
