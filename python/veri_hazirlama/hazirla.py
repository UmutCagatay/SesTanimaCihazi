"""Butun kaynaklari Edge Impulse'a yuklenecek 1 sn'lik (v4: 2 sn) parcalara donusturur.

Kullanim:  python hazirla.py          (once: pip install -r requirements.txt; v5'ten beri scipy de gerekli)
Cikti:     C:\\Projeler\\Tasarim\\Veri\\hazir\\<SURUM>\\train\\<sinif>.<kaynak>.<no>.wav
           C:\\Projeler\\Tasarim\\Veri\\hazir\\<SURUM>\\test\\...
           C:\\Projeler\\Tasarim\\Veri\\hazir\\<SURUM>\\ozet.csv
Dosya adinin ilk kismi (ilk noktaya kadar) = etiket -> Edge Impulse adi okuyup etiketler.

Her kaynak dosya icin:
 (Uretilen/sentetik alarm sesleri 26 Kasim'da cikarildi: gercekci degildi.)
 1. Oku -> mono -> 16 kHz (soxr, dogru suzgecle)
 2. Seviye: hazir klipler bizim kisik kayitlarimiza yaklastirilir (tepe -30..-10 dBFS, rastgele).
    Kendi kayitlarimiz (Kayitlar\\tani_deneme\\noise_floor) oldugu gibi kalir.
 3. 1 sn pencere, 0,5 sn kaydirma. Hedef seslerde SESSIZ pencereler atilir
    (pencere enerjisi, dosyanin en guclu penceresinden 20 dB'den fazla dusukse).
    Arka planda hepsi kalir.
 4. Egitim/test bolmesi KAYIT bazinda: ayni kaynagin butun parcalari ayni tarafa (%80 / %20).
    ESC-50 ve FSD50K ayni Freesound kaydini iceriyorsa ikisi de ayni tarafa duser.

v3 (27 Kasim 2026, Dokuman v2.3):
 - SIREN YOK: siren sinifi cikarildi, verisi hicbir sinifa girmez (ESC-50 siren + FSD50K_secim\\siren atlanir).
 - Alarm bolmesi ELLE: ayni cihazin "kardes" kayitlari (ayni dedektorun farkli mesafe/oda kayitlari)
   ayni tarafa; test icin cesitli (T3 dedektor, gurultulu mutfak/ic mekan, korna, sirenimsi) ~%25 kayit.
 - Cikti yeni klasore (hazir_v3); v2 karsilastirma icin duruyor.

v4 (27 Kasim 2026, Dokuman v2.6 - Deneme 2b):
 - v3 ile ayni, tek fark PENCERE = 2 sn (alarmin zaman desenini gormek icin). Cikti hazir_v4.
 - Dokuman v2.9: 2b kullanilmiyor -> varsayilan yine v3 (1 sn). v4 icin PENCERE ve SURUM satirlarini degistir.

v5 (HAZIRLANIYOR - 30 Kasim 2026, Dokuman v2.13). Cikti hazir_v5; hazir_v3 (kullanilan model) duruyor.
 - EKLENDI: yuksek geciren suzgec (v2.17: 30 Hz, once 100 Hz), cihazdakinin aynisi (esp/cihaz/hpf.h: 2. derece Butterworth,
   RBJ biquad, Q = 1/sqrt(2)). Butun kaynaklara, 16 kHz'e donusumden sonra, seviye esitlemeden ONCE.
   Kendi kayitlarimiz suzgecsiz alindigi icin onlara da uygulanir. HPF_HZ = 0 -> kapali (v3 ile ayni).
 - SONRA EKLENECEK: kapi verisi temizligi (Veri\\kararlar\\kapi_temizlik.csv), "kapi parcasinda vurus olmali" kurali,
   cihazla hedefli kayitlar (seviye degismeden) + ayri cihaz test kumesi.
"""
import csv, hashlib, sys, zlib
from pathlib import Path
import numpy as np, soundfile as sf, soxr
from scipy.signal import lfilter

FS = 16000
PENCERE, ADIM = FS, FS // 2       # v3 (kullanilan model): 1 sn. v4 (Deneme 2b, kullanilmiyor): PENCERE = 2 * FS
SESSIZ_DB = 20          # en guclu pencereden bu kadar dusuk pencere "sessiz" sayilir
TEPE_ARALIK = (-30, -10)
HPF_HZ = 30             # v5: cihazla ayni yuksek geciren suzgec, esp/cihaz/hpf.h HPF_HZ ile AYNI olmali (0 = kapali)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
VERI = Y.HAM                    # indirilen veri setleri (Veri/ham); uretilen parcalar Y.HAZIR
# --- DENEME (26 Kasim 2026): bol siniflarda ortusmeyi kaldirarak dengeleme ---
# v1 (Veri\hazir): butun siniflar 0,5 sn kaydirma -> arka plan alarmin ~6 kati.
# v2 (Veri\hazir_v2): bol siniflar 1 sn kaydirma (ortusme yok), az siniflar 0,5 sn -> fark ~3 kat.
# GERI DONUS: SURUM = "hazir" ve ADIM_SINIF = {} yap (v1 klasoru zaten duruyor).
SURUM = "hazir_v5"   # v5 hazirlaniyor (Dokuman v2.13); kullanilan model hazir_v3 ile egitildi.
# v3/v4 notu:   # v4 icin: SURUM = "hazir_v4" ve PENCERE = 2 * FS (Deneme 2b; Dokuman v2.9: kullanilmiyor)
ADIM_SINIF = {"arka_plan": FS, "kapi_calma": FS}   # digerleri ADIM (0,5 sn)
CIKTI = Y.HAZIR / SURUM

ESC50_SINIF = {
    "door_wood_knock": "kapi_calma",
    # arka plan: sade bir ev sesi secimi
    "footsteps": "arka_plan", "keyboard_typing": "arka_plan", "vacuum_cleaner": "arka_plan",
    "washing_machine": "arka_plan", "pouring_water": "arka_plan", "clock_tick": "arka_plan",
    "laughing": "arka_plan", "coughing": "arka_plan", "door_wood_creaks": "arka_plan",
    "toilet_flush": "arka_plan", "brushing_teeth": "arka_plan", "can_opening": "arka_plan",
}
HEDEF = {"kapi_calma", "kapi_zili", "alarm"}
ATLA_KLASOR = {"siren"}                       # v2.2: siren verisi tamamen kenarda

# Alarm: ayni cihazin kardes kayitlari -> ortak anahtar (ayni tarafa duser)
ALARM_AILE = {"369847": "aile_spl_dedektor", "369848": "aile_spl_dedektor",
              "608737": "aile_ladako", "608738": "aile_ladako", "608739": "aile_ladako",
              "856775": "aile_firstalert", "856776": "aile_firstalert", "856778": "aile_firstalert",
              "874697": "aile_panel", "874698": "aile_panel"}
# Alarm test tarafi (elle, cesitli): T3 dedektor (2 perspektif), gurultulu mutfak, FSD50K T3,
# korna (System Sensor), sirenimsi (404161), gurultulu ic mekan, 4 kHz bip, hizli bip
ALARM_TEST = {"aile_spl_dedektor", "464659", "666761", "182401", "736926", "404161",
              "804505", "827736", "170944"}

def kaynaklari_topla():
    """(dosya, sinif, kaynak_anahtari, kendi_kaydimiz_mi) listesi"""
    l = []
    esc = VERI / "ESC-50-master"
    for s in csv.DictReader(open(esc / "meta" / "esc50.csv", encoding="utf-8")):
        if s["category"] in ESC50_SINIF:
            l.append((esc / "audio" / s["filename"], ESC50_SINIF[s["category"]], f"fs{s['src_file']}", False))
    for p in sorted((VERI / "FSD50K_secim").glob("*/*.mp3")):
        if p.parent.name in ATLA_KLASOR:
            continue
        anahtar = ALARM_AILE.get(p.stem, f"fs{p.stem}") if p.parent.name == "alarm" else f"fs{p.stem}"
        l.append((p, p.parent.name, anahtar, False))
    for p in sorted((VERI / "freesound_alarm").glob("*.mp3")):     # gercek alarm kayitlari
        l.append((p, "alarm", ALARM_AILE.get(p.stem, f"fs{p.stem}"), False))
    for p in sorted((Y.KAYIT_TANI / "noise_floor").glob("*.wav")):
        sinif = "kapi_calma" if "kapi_calma" in p.stem else "arka_plan"
        l.append((p, sinif, f"kendi_{p.stem}", True))
    return l

def bolum(anahtar, sinif=None):
    if sinif == "alarm":                                   # alarm: elle secilmis test kumesi
        return "test" if anahtar.removeprefix("fs") in ALARM_TEST else "train"
    return "test" if zlib.crc32(anahtar.encode()) % 5 == 0 else "train"

def hpf_katsayi(fc, fs=FS):
    """esp/cihaz/hpf.h ile AYNI formul (RBJ biquad, 2. derece Butterworth yuksek geciren)."""
    w = 2 * np.pi * fc / fs; c = np.cos(w); al = np.sin(w) / (2 * np.sqrt(0.5)); a0 = 1 + al
    b = np.array([(1 + c) / 2, -(1 + c), (1 + c) / 2]) / a0
    a = np.array([1.0, -2 * c / a0, (1 - al) / a0])
    return b, a

def oku_16k(p):
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != FS:
        x = soxr.resample(x, sr, FS, quality="HQ")
    return x.astype(np.float32)

def main():
    for b in ("train", "test"):
        (CIKTI / b).mkdir(parents=True, exist_ok=True)
    kaynaklar = kaynaklari_topla()
    print("Kaynak dosya:", len(kaynaklar))
    ozet = {}
    hatalar = 0
    for i, (p, sinif, anahtar, kendi) in enumerate(kaynaklar, 1):
        try:
            x = oku_16k(p)
        except Exception as e:
            hatalar += 1
            print(f"  okunamadi: {p.name} ({e})")
            continue
        if HPF_HZ > 0:                                        # v5: cihazla ayni suzgec, seviye esitlemeden once
            x = lfilter(*hpf_katsayi(HPF_HZ), x).astype(np.float32)
        if len(x) < PENCERE:                                  # pencereden kisa -> sona sessizlik ekle
            x = np.pad(x, (0, PENCERE - len(x)))
        tepe = np.max(np.abs(x))
        if tepe < 1e-6:
            continue
        if not kendi:                                         # seviyeyi bizim kayitlara yaklastir
            rng = np.random.default_rng(zlib.crc32(anahtar.encode() + p.name.encode()))
            x = x / tepe * 10 ** (rng.uniform(*TEPE_ARALIK) / 20)
        bas = range(0, len(x) - PENCERE + 1, ADIM_SINIF.get(sinif, ADIM))
        rms = np.array([np.sqrt(np.mean(x[b:b + PENCERE] ** 2)) + 1e-12 for b in bas])
        db = 20 * np.log10(rms)
        tut = db >= db.max() - SESSIZ_DB if sinif in HEDEF else np.ones(len(rms), bool)
        b_ = bolum(anahtar, sinif)
        for n, (b, ok) in enumerate(zip(bas, tut)):
            if not ok:
                continue
            parca = np.clip(x[b:b + PENCERE], -1, 1)
            if not np.any(parca):            # tamamen sifir (dijital sessizlik): bizim mikrofon
                continue                     # hic boyle ses uretmez; Edge Impulse de kopyalari reddeder
            sf.write(str(CIKTI / b_ / f"{sinif}.{anahtar}_{p.stem}.{n:03d}.wav"), parca, FS, subtype="PCM_16")
            ozet[(sinif, b_)] = ozet.get((sinif, b_), 0) + 1
        if i % 200 == 0:
            print(f"{i}/{len(kaynaklar)}")
    with open(CIKTI / "ozet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sinif", "bolum", f"parca_{PENCERE // FS}sn"])
        for k in sorted(ozet): w.writerow([*k, ozet[k]])
    print(f"\nBitti (okunamayan: {hatalar}) -> {CIKTI}. {PENCERE // FS} sn'lik parca sayilari:")
    for s in sorted({k[0] for k in ozet}):
        tr, te = ozet.get((s, "train"), 0), ozet.get((s, "test"), 0)
        print(f"  {s:11s} train={tr:5d}  test={te:4d}  (~{(tr + te) * ADIM_SINIF.get(s, ADIM) / FS / 60:.1f} dk ozgun ses)")

if __name__ == "__main__":
    main()
