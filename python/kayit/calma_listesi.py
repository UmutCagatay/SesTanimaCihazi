"""Telefondan calinacak cihaz kayit listesi (Faz 3 - cihaz verisi, Dokuman v2.14).

Kullanim:  python calma_listesi.py test      (Oturum 1: cihaz test kumesi - DEGISTIRME, test kaydi bununla alindi)
           python calma_listesi.py deneme    (uctan uca deneme: egitim tarafi, 2+2+2 klip)
           python calma_listesi.py <kume>    (Faz 5 egitim kaydi, asagida) | python calma_listesi.py hepsi (Faz 5 listelerinin hepsi)
  Faz 5 (5 Aralik 2026, Dokuman v2.28):
           egitim_yakin      laptoptan, ~70 cm (kaydet.py --cal)       egitim_uzak  telefondan, 2,5 m, 7/15
           yuksek            telefon EN YUKSEK seste, 10-20 cm (egitim tarafi alarm + zil)
           dogrulama         telefondan, ~70 cm, 10/15 (egitime GIRMEYEN klipler, Veri/kararlar/dogrulama_klipleri.csv)
           dogrulama_yuksek  dogrulama alarmlari, telefon en yuksek seste, 10-20 cm
           cv_egitim_1 / cv_egitim_2   Common Voice E_telefon yarilari (1: laptop, 2: telefon)
           cv_dogrulama      Common Voice D (telefon)      cv_test   Common Voice T (ek konusma testi, telefon, kullanicinin odasi)
Cikti (depo DISI, kisisel):  Kayitlar\\calma_listeleri\\<rol>\\liste_<kume>.wav  (48 kHz, telefona atilir)
                             Kayitlar\\calma_listeleri\\<rol>\\liste_<kume>.csv  (zaman cizelgesi -> etiketle.py)

Neden boyle:
 - Klipler hazirla.py'nin AYNI egitim/test bolmesinden secilir (bolum()) -> test tarafi klipler
   yalniz cihaz test kumesine, egitim tarafi klipler yalniz cihaz egitimine girer (sizinti yok).
 - Basta ve sonda bir ISARET sesi (500 -> 4000 Hz kayan ton, "klaket"): etiketle.py kayitta bunu bulur,
   cizelgedeki her klibin kaydin hangi saniyesine dustugunu hesaplar (sondaki isaret saat kaymasini olcer).
 - Seviye: her klibin en yuksek 1 sn'lik penceresinin RMS'i ayni (-20 dBFS), tepe en fazla -1 dBFS.
   Son seviyeyi telefonun ses ayari belirler.
 - Klip sonrasi 6 sn sessizlik: uyari bitis kurali sesi ~4 sn uzatabilir, sonraki klibe tasmasin.
 - Kapi: yalniz gercek kapi klipleri (ESC-50 door_wood_knock + FSD50K'da basliginda "door" gecenler).
 - Kendi kayitlarimiz (Kayitlar\\tani_deneme\\noise_floor) listeye girmez.
 - v2.16: ARKA PLAN klipleri de telefondan calinir (ESC-50 ev sesleri, tarafini izler). Hedef sesler hep
   telefondan, arka plan hic telefondan gelmezse model "telefon sesi = hedef ses" kisayolunu ogrenebilir.
   Test listesinde bu kisayolu OLCMEK icin, egitim listesinde KIRMAK icin. Kategoriler sirayla donulur
   (cesitlilik), ayni kaynak kayittan ikinci klip alinmaz.
"""
import csv, re, sys, zlib
from pathlib import Path
import numpy as np, soundfile as sf, soxr
from scipy.signal import chirp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
from veri_hazirlama import hazirla as H

FS, FS_CIKIS = H.FS, 48000
KLASOR = Y.CALMA
# Her liste rolune gore alt klasore: test (egitime asla) / egitim / dogrulama / deneme
KUME_ROL = {"test": "test", "cv_test": "test", "deneme": "deneme",
            "egitim_yakin": "egitim", "egitim_uzak": "egitim", "yuksek": "egitim", "cv_egitim_1": "egitim", "cv_egitim_2": "egitim",
            "dogrulama": "dogrulama", "dogrulama_yuksek": "dogrulama", "cv_dogrulama": "dogrulama"}

def liste_yolu(kume, uzanti):
    d = KLASOR / KUME_ROL[kume]
    d.mkdir(parents=True, exist_ok=True)
    return d / f"liste_{kume}.{uzanti}"

# kume -> sinif -> (bolum, en_fazla_klip (None = hepsi), en_uzun_sn)
SECIM = {
    "test":   {"alarm": ("test", None, 20), "kapi_zili": ("test", None, 12), "kapi_calma": ("test", 10, 6),
               "arka_plan": ("test", 20, 5)},
    "deneme": {"alarm": ("train", 2, 12), "kapi_zili": ("train", 2, 8), "kapi_calma": ("train", 2, 5)},
}
# --- Faz 5 egitim kaydi (5 Aralik 2026) ---
# Dogrulama klipleri: egitim tarafindan ayrilir, ne laptop/telefon egitim listesine ne hazirla.py v5'e girer
# (Model3 secimi bunlarla yapilir; model sinavda calistigi soruyu gormesin). Alarm turlere gore elle
# (Olcumler\alarm_spektrogram): 345497 T3 dedektor · 155006 surekli bip (~3 kHz) · aile_panel bina paneli
# (uzun bip + tekrarli bip) · 124734 genis bantli T3. Sirenimsi alarm ayrilmadi: egitimde yalniz iki tane var
# (792484, 245025), biri gidince egitimde neredeyse hic kalmaz (testte 404161 var).
DOGRULAMA_ALARM = {"fs345497", "fs155006", "aile_panel", "fs124734"}
DOGRULAMA_SAYI = {"kapi_zili": 8, "kapi_calma": 4, "arka_plan": 12}   # arka plan: ESC-50 her kategoriden 1
# Zil ve kapi dogrulamasi yalniz kardesi olmayan kliplerden (yukleyicinin bu sinifta baska kaydi yok; tek_kayitli()):
# ilk secimde 8 dogrulama zilinin 6'sinin kardesi egitimdeydi (5 Aralik 2026, Gunluk 13).
DOGRULAMA_CSV = Y.KARARLAR / "dogrulama_klipleri.csv"
EGITIM_SAYI = {"alarm": (None, 20), "kapi_zili": (40, 12), "kapi_calma": (20, 6), "arka_plan": (60, 5)}  # (adet, en_uzun sn)
YUKSEK_SAYI = {"alarm": (8, 12), "kapi_zili": (8, 12)}           # kisa tutulur (kulak, ev); egitim tarafindan
ESC50_KATEGORI = [k for k, v in H.ESC50_SINIF.items() if v == "arka_plan"]
CV = H.VERI / "common_voice_tr"
CV_KUME = {"cv_egitim_1": ("E_telefon", 0), "cv_egitim_2": ("E_telefon", 1), "cv_dogrulama": ("D", None), "cv_test": ("T", None)}
CV_ARA_SN = 1.0           # konusma klipleri arasi (konusma hedef degil, olay olcumu yok)
# Telefondan calinan listelerde basta 20 sn sessizlik (laptop listelerinde 10): kullanici kaydi baslatir, telefonda
# CAL'a basar ve odadan cikar; ilk isaretten once olan her ses etiketlemede "disari" (olcume/egitime girmez).
TELEFON = {"egitim_uzak", "yuksek", "dogrulama", "dogrulama_yuksek", "cv_egitim_2", "cv_dogrulama", "cv_test"}
TELEFON_KURULUM_SN = 20.0
FAZ5 = ["egitim_yakin", "egitim_uzak", "yuksek", "dogrulama", "dogrulama_yuksek"] + list(CV_KUME)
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
    """FSD50K kapi kliplerinden basliginda/etiketinde kapi gecenler (Veri\\kararlar\\kapi_kontrol.csv)."""
    s = set()
    for r in csv.DictReader(open(Y.KARARLAR / "kapi_kontrol.csv", encoding="utf-8-sig"), delimiter=";"):
        if r["kapi_kelimesi"].strip().lower() == "evet": s.add(r["id"])
    return s

def temizlikte_cikan():
    """Veri\\kararlar\\zil_temizlik.csv'de karar = cikar olan klipler (zil olmayan anons/uyari sesleri; 5 Aralik 2026).
    Yalniz Faz 5 secimini etkiler; test ve deneme listeleri kaydedildigi icin degismez."""
    yol = Y.KARARLAR / "zil_temizlik.csv"
    if not yol.exists(): return set()
    return {r["freesound_id"] for r in csv.DictReader(open(yol, encoding="utf-8")) if r["karar"] == "cikar"}

def yukleyici_sayilari():
    """Freesound yukleyicisi (FSD50K_secim/liste.csv 'kullanici') ve sinif basina yukleyicinin klip sayisi (egitim + test).
    Ayni kisinin ayni siniftaki kayitlari cogu zaman ayni cihaz: ayni zilin perdesi degistirilmis kopyalari, ayni kapiya
    art arda vurus kayitlari ('kardes' kayitlar). Dosya bazinda bolununce iki tarafa dusup dogrulamayi iyimser yapar."""
    yuk = {r["freesound_id"]: r["kullanici"] for r in
           csv.DictReader(open(H.VERI / "FSD50K_secim" / "liste.csv", encoding="utf-8"))}
    say = {}
    for s in ("kapi_zili", "kapi_calma"):
        for p in (H.VERI / "FSD50K_secim" / s).glob("*.mp3"):
            u = yuk.get(p.stem)
            if u: say[(s, u)] = say.get((s, u), 0) + 1
    return yuk, say

def turetilmis():
    """Aciklamasina gore baska bir kayittan turetilmis klipler (remix, 'derived from', 'version of', 'mix of').
    Yukleyici farkli olabilir (ornek: 273719 = 70102'nin remix'i, o da 87151'in kaynaginin) -> kardes kontrolu yakalamaz.
    Kaynak: Veri\\kararlar\\etiket_kontrol.csv (zil) ve kapi_kontrol.csv (kapi). Dogrulamaya girmez (5 Aralik 2026)."""
    kalip = re.compile(r"remix|derived|version of|mix of", re.I)
    s = set()
    for dosya, kimlik, aciklama in (("etiket_kontrol.csv", "freesound_id", "aciklama_ilk200"),
                                    ("kapi_kontrol.csv", "id", "aciklama")):
        for r in csv.DictReader(open(Y.KARARLAR / dosya, encoding="utf-8-sig"), delimiter=";"):
            if kalip.search(r.get(aciklama, "")): s.add(r[kimlik])
    return s

def tek_kayitli(p, sinif, yuk_say):
    """Dogrulamaya yalniz bu sinifta TEK kaydi olan yukleyicinin klibi girer. ESC-50 klibinin yukleyicisi yerelde
    bilinmiyor -> alinmaz."""
    yuk, say = yuk_say
    if "FSD50K_secim" not in str(p): return False
    u = yuk.get(p.stem)
    return u is not None and say.get((sinif, u), 0) == 1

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
    if kume in FAZ5: return sec_faz5(kume)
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

def egitim_adaylari():
    """Egitim tarafi adaylar (sinif -> [(dosya, anahtar)], sabit sira). Kapi: yalniz gercek kapi klipleri
    (kapi temizliginde arka plana tasinan klipler kapi_kelimesi = HAYIR oldugu icin zaten disarida)."""
    kapi_ok = kapi_kelimeli()
    cikan = temizlikte_cikan()
    ad = {s: [] for s in SIRA}
    for p, sinif, anahtar, kendi in H.kaynaklari_topla():
        if kendi or sinif not in ad or H.bolum(anahtar, sinif) != "train": continue
        if sinif == "kapi_zili" and p.stem in cikan: continue          # zil olmayan klip (zil_temizlik.csv)
        if sinif == "kapi_calma" and "ESC-50" not in str(p) and p.stem not in kapi_ok: continue
        if sinif == "arka_plan" and "ESC-50" not in str(p): continue
        ad[sinif].append((p, anahtar))
    for s in ad: ad[s].sort(key=lambda t: zlib.crc32(t[0].name.encode()))
    return ad

def dogrulama_secimi(ad):
    """Egitimden ayrilan dogrulama klipleri (sinif -> [(dosya, anahtar)]). liste_deneme'nin klipleri (dongu ve
    hoparlor testinde calindi) secilmez. Sabit sira -> her calistirmada ayni secim."""
    deneme = {a for _, _, a, _ in sec("deneme")}
    d = {"alarm": [t for t in ad["alarm"] if t[1] in DOGRULAMA_ALARM]}
    yuk = yukleyici_sayilari()
    turev = turetilmis()
    for s in ("kapi_zili", "kapi_calma"):
        d[s], gor = [], set()
        for p, a in ad[s]:
            if a in deneme or a in gor: continue
            if not tek_kayitli(p, s, yuk): continue      # kardes kaydi olabilen klip dogrulamaya girmez (5 Aralik 2026)
            if p.stem in turev: continue                  # baska kayittan turetilmis (remix vb.) klip de girmez
            gor.add(a); d[s].append((p, a))
            if len(d[s]) == DOGRULAMA_SAYI[s]: break
    d["arka_plan"] = kategoriye_yay([t for t in ad["arka_plan"] if t[1] not in deneme], DOGRULAMA_SAYI["arka_plan"])
    with open(DOGRULAMA_CSV, "w", newline="", encoding="utf-8") as f:   # hazirla.py v5 bunu okuyup egitimden cikarir
        w = csv.writer(f); w.writerow(["sinif", "anahtar", "dosya"])
        for s in SIRA:
            for p, a in d[s]: w.writerow([s, a, str(p.relative_to(H.VERI))])
    return d

def sec_faz5(kume):
    ad = egitim_adaylari()
    dog = dogrulama_secimi(ad)
    if kume in ("dogrulama", "dogrulama_yuksek"):
        siniflar = ["alarm"] if kume == "dogrulama_yuksek" else SIRA
        return [(s, p, a, 20 if s == "alarm" else 12 if s == "kapi_zili" else 6 if s == "kapi_calma" else 5)
                for s in siniflar for p, a in dog[s]]
    disari = {a for s in dog for _, a in dog[s]}
    kalan = {s: [t for t in ad[s] if t[1] not in disari] for s in SIRA}
    if kume == "yuksek":
        return [(s, p, a, YUKSEK_SAYI[s][1]) for s in YUKSEK_SAYI for p, a in kalan[s][:YUKSEK_SAYI[s][0]]]
    yari = 0 if kume == "egitim_yakin" else 1
    secilen = []
    for s in SIRA:
        adet, en_uzun = EGITIM_SAYI[s]
        l = kategoriye_yay(kalan[s], adet) if s == "arka_plan" else kalan[s][:adet] if adet else kalan[s]
        # sirayla iki yariya. Arka plan listesi kategorileri turlar halinde donuyor (12'li tur): her turda
        # tek/cift degistirilir -> her yarida butun kategoriler olur (klavye, su dokme, supurge iki yarida da).
        n = len({kategori for kategori in esc50_kategori().values()} & set(ESC50_KATEGORI)) if s == "arka_plan" else 0
        secilen += [(s, p, a, en_uzun) for i, (p, a) in enumerate(l) if (i + (i // n if n else 0)) % 2 == yari]
    return secilen

def cv_listesi(kume):
    """Common Voice konusma listesi: isaret sesi YOK (kayan ton egitimde arka plan sayilmasin; etiket
    etiketle.py --arka-plan --kirp 10 ile, butun kayit arka plan). Basta 10 sn sessizlik, klipler arasi 1 sn."""
    grup, yari = CV_KUME[kume]
    sat_cv = sorted((r for r in csv.DictReader(open(CV / "secim.csv", encoding="utf-8")) if r["grup"] == grup),
                    key=lambda r: r["dosya"])
    if yari is not None: sat_cv = sat_cv[yari::2]
    kur = TELEFON_KURULUM_SN if kume in TELEFON else KURULUM_SN
    parca, sat, t = [np.zeros(int(kur * FS), np.float32)], [], kur
    for i, r in enumerate(sat_cv, 1):
        x, _ = hazirla_klip(H.oku_16k(CV / "secilen" / grup / r["dosya"]), 10)
        sat.append(dict(no=i, sinif="konusma", bas=round(t, 4), bit=round(t + len(x) / FS, 4),
                        kaynak=r["client_id"][:12], bolum=grup, dosya=r["dosya"], aktif=""))
        parca += [x, np.zeros(int(CV_ARA_SN * FS), np.float32)]; t += len(x) / FS + CV_ARA_SN
    parca.append(np.zeros(int(SON_SN * FS), np.float32)); t += SON_SN
    return np.concatenate(parca), sat, t

def yaz_liste(kume, y, sat, t):
    y48 = soxr.resample(y, FS, FS_CIKIS, quality="HQ")
    wav, cz = liste_yolu(kume, "wav"), liste_yolu(kume, "csv")
    sf.write(str(wav), np.clip(y48, -1, 1), FS_CIKIS, subtype="PCM_16")
    with open(cz, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sat[0])); w.writeheader(); w.writerows(sat)
    print(f"{wav}\nToplam {t / 60:.1f} dk  ->  kaydet.py suresi en az {int(t + 30)} sn"
          + ("   !!! 20 dk'yi asiyor (kaydet.py en fazla 1200 sn)" if t + 30 > 1200 else ""))

def main():
    kume = sys.argv[1] if len(sys.argv) > 1 else ""
    if kume == "hepsi":
        for k in FAZ5:
            print(f"--- {k}"); sys.argv[1:] = [k]; main()
        return
    if kume not in SECIM and kume not in FAZ5:
        raise SystemExit("Kullanim: python calma_listesi.py test|deneme|hepsi|" + "|".join(FAZ5))
    KLASOR.mkdir(parents=True, exist_ok=True)
    if kume in CV_KUME:
        y, sat, t = cv_listesi(kume); yaz_liste(kume, y, sat, t)
        print(f"  konusma {len(sat):3d} klip  {sum(r['bit'] - r['bas'] for r in sat):6.1f} sn ses")
        return
    secilen = sec(kume)
    rng = np.random.default_rng(1)
    rng.shuffle(secilen)                      # siniflar karisik sirada (sabit tohum -> her seferinde ayni)
    parca, sat = [], []
    t = 0.0
    def ekle(x):
        nonlocal t
        parca.append(x); t += len(x) / FS
    def sessiz(sn): ekle(np.zeros(int(sn * FS), np.float32))
    sessiz(TELEFON_KURULUM_SN if kume in TELEFON else KURULUM_SN)
    m = isaret(); sat.append(dict(no=0, sinif="isaret", bas=t, bit=t + len(m) / FS, kaynak="baslangic", bolum="", dosya="", aktif="")); ekle(m)
    sessiz(ISARET_SONRA_SN)
    for i, (s, p, anahtar, en_uzun) in enumerate(secilen, 1):
        x, ara = hazirla_klip(H.oku_16k(p), en_uzun)
        sat.append(dict(no=i, sinif=s, bas=round(t, 4), bit=round(t + len(x) / FS, 4), kaynak=anahtar,
                        bolum=SECIM[kume][s][0] if kume in SECIM else ("dogrulama" if kume.startswith("dogrulama") else "train"),
                        dosya=str(p.relative_to(H.VERI)),
                        aktif="|".join(f"{a:.2f}-{b:.2f}" for a, b in ara)))
        ekle(x); sessiz(ARA_SN)
    m = isaret(); sat.append(dict(no=len(secilen) + 1, sinif="isaret", bas=round(t, 4), bit=round(t + len(m) / FS, 4), kaynak="bitis", bolum="", dosya="", aktif="")); ekle(m)
    sessiz(SON_SN)
    y = np.concatenate(parca)
    y48 = soxr.resample(y, FS, FS_CIKIS, quality="HQ")
    wav, cz = liste_yolu(kume, "wav"), liste_yolu(kume, "csv")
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
