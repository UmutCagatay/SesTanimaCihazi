"""Butun kaynaklari Edge Impulse'a yuklenecek 1 sn'lik (v4: 2 sn) parcalara donusturur.

Kullanim:  python hazirla.py          (once: pip install -r requirements.txt; v5'ten beri scipy de gerekli)
Cikti:     C:\\Projeler\\Tasarim\\Veri\\hazir\\<SURUM>\\train\\<sinif>.<kaynak>.<no>.wav
           C:\\Projeler\\Tasarim\\Veri\\hazir\\<SURUM>\\test\\...
           C:\\Projeler\\Tasarim\\Veri\\hazir\\<SURUM>\\ozet.csv
Dosya adinin ilk kismi (ilk noktaya kadar) = etiket -> Edge Impulse adi okuyup etiketler.

Her kaynak dosya icin (v3 kurallari; v5'te degisenler asagida "v5" bolumunde):
 (Uretilen/sentetik alarm sesleri 26 Kasim'da cikarildi: gercekci degildi.)
 1. Oku -> mono -> 16 kHz (soxr, dogru suzgecle)
 2. Seviye: hazir klipler bizim kisik kayitlarimiza yaklastirilir (tepe -30..-10 dBFS, rastgele).
    Kendi kayitlarimiz (v3: Kayitlar\\tani_deneme\\noise_floor) oldugu gibi kalir.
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

v5 (Faz 6, 8 Aralik 2026, Dokuman v2.35 Bolum 8 "toplu liste"). Cikti hazir_v5 (Model3); hazir_v3 (Model2) duruyor.
 Kullanim: python hazirla.py --say (on sayim, dosya yazmaz) | --deneme (kucuk deneme) | (bos) tam uretim.
 - Yuksek geciren suzgec 30 Hz, cihazdakinin aynisi (esp/cihaz/hpf.h). Butun kaynaklara, seviye esitlemeden ONCE.
 - Kaynaklar: eski kaynaklar (eski egitim/test bolmesi aynen) + FSD50K arka plan (935) + Common Voice E_dogrudan
   (hep egitim) + ESC-50 ek 15 kategori + kendi kayitlar (YALNIZ Kayitlar\\egitim; test/dogrulama/tani_deneme -> DUR).
   Disarida: dogrulama klipleri, zil temizligi (cikar), ESC-50 kapi kaydinin FSD50K'da cifti olan kopyasi, noise_floor.
 - Kapi temizligi (kapi_temizlik.csv) + kapida vurussuz pencereler atilir.
 - Seviye: internet hedef klipleri -40..-1, internet arka plani -30..-10 dBFS; kendi kayitlar degismez.
 - Kendi kayitlar: etiketler _etiket.csv'den; arka plan ve kapi 1 sn, alarm ve zil 0,5 sn aralik; belirsiz/isaret/disari girmez.
 - Karistirma (yalniz egitim tarafi, yerine gecer): alarm/zil + konusma ya da ev sesi (5-15 dB), Common Voice + ev sesi
   (0-10 dB). Ayrinti asagida "Karistirmalar".
 - 16 bite yazilinca sifira donen (dijital sessiz) pencereler atilir (arka plan dahil).

v5.1 (Faz 6, 9 Aralik 2026; Model3 = Studio'da hazir_v5 eksi bu 85 parca). Cikti hazir_v5_1 (= hazir_v5 eksi 85 parca).
 - "Gorunmez parcalar" yazilmaz: Veri\kararlar\gorunmez_parcalar.csv (85 egitim hedef parcasi: kendi 40, internet 45).
   Olcut: parcanin MFE ozellikleri (noise floor -60 dB) sessiz oda sablonuna, sessiz parcalarin en uzagi kadar yakin
   (ozellik basina ortalama mutlak fark <= 0,0053) -> model icin sessiz odadan ayirt edilemez; iki etiketle
   (arka plan + agirlikli zil) ogretilince sessizlikte yanlis zil uyarisi veriyordu. Olcum Edge Impulse Studio
   API'siyle yapildi (Olcumler\faz6_teshis\); liste burada sabit karar olarak okunur.

v5.2 (Faz 6b, 9 Aralik 2026 aksam). Cikti hazir_v5_2 = hazir_v5_1 + yeni parcalar (eski parcalar birebir ayni kalir,
 Studio'ya yalniz yeniler yuklenir). Neden: Model3 testte laptop fanini (3,1-3,7 kHz islik) kapi zili sandi.
 - Yeni egitim kayitlari (Kayitlar\egitim\kayit_fan_*.wav, kayit_nefes.wav) arka plan: kod degismedi (klasor zaten okunuyor).
 - FAN EK KOPYASI: egitim tarafi internet alarm/zil penceresi karistirmaya uygunsa (kaplama >= %80) ve temiz kalan
   yaridaysa (cift numara), ayrica fan'li bir kopyasi yazilir: <ad>.fan.wav. Temiz hali yerinde kalir. Fan kesiti
   egitim fan kayitlarindan (bas/son 5 sn haric, 30 Hz suzgecli), hedef 5-15 dB baskin. Yalniz arka plana eklenen fan
   "islik = arka plan" ogretip fan acikken calan zili kacirtabilirdi. Kendi kayitlara karistirma yok (eski kural).
"""
import argparse, csv, re, subprocess, sys, zlib
from collections import namedtuple
from pathlib import Path
import numpy as np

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
SURUM = "hazir_v5_2"   # v5.2 = hazir_v5_1 + fan/nefes arka plani + fan ek kopyalari; v5.1 = Model3 (hazir_v5 eksi gorunmez parcalar); v5 Studio'ya yuklenen kume; Model2 hazir_v3 ile egitildi.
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

# --- v5 (Faz 6, Dokuman v2.35 Bolum 8 "toplu liste") ---
ESC50_EK = {k: "arka_plan" for k in (            # 15 ek kategori (v2.27 "sart"); tonlu/ilgisiz gruplar YOK
    "mouse_click", "clapping", "breathing", "snoring", "sneezing", "drinking_sipping", "glass_breaking",
    "water_drops", "crackling_fire", "dog", "cat", "rain", "wind", "thunderstorm", "chirping_birds")}
GIRMEZ_ETIKET = {"belirsiz", "isaret", "disari"}  # kendi kayitlarda: hicbir sinifa girmez
Kaynak = namedtuple("Kaynak", "yol sinif anahtar grup taraf kendi")   # taraf None -> bolum()

def _karar_oku(ad):
    return list(csv.DictReader(open(Y.KARARLAR / ad, encoding="utf-8")))

def test_korumasi(yol):
    """Test ve dogrulama kayitlari egitime ASLA girmez (v2.29 klasor kurali)."""
    y = Path(yol).resolve()
    for yasak in (Y.KAYIT_TEST, Y.KAYIT_DOGRULAMA, Y.KAYIT_TANI):
        if y.is_relative_to(yasak.resolve()):
            sys.exit(f"DUR: test/dogrulama/tani_deneme kaydi okunmaya calisildi: {y}")

def kaynaklari_topla():
    """v5 kaynak listesi -> [Kaynak]. Kendi kayitlarin etiketleri pencere pencere ayrica okunur (kendi=True)."""
    dogrulama = {r["anahtar"] for r in _karar_oku("dogrulama_klipleri.csv")}          # 28 kaynak, egitimden cikar
    zil_cikar = {r["freesound_id"] for r in _karar_oku("zil_temizlik.csv") if r["karar"] == "cikar"}
    kapi_karar = {r["freesound_id"]: r["karar"] for r in _karar_oku("kapi_temizlik.csv")}
    fsd_kapi = {p.stem for p in (VERI / "FSD50K_secim" / "kapi_calma").glob("*.mp3")}
    l, disarida = [], {}
    def disari(neden): disarida[neden] = disarida.get(neden, 0) + 1

    esc = VERI / "ESC-50-master"
    for s in csv.DictReader(open(esc / "meta" / "esc50.csv", encoding="utf-8")):
        kat, anahtar = s["category"], f"fs{s['src_file']}"
        if kat in ESC50_SINIF:   sinif, grup = ESC50_SINIF[kat], ("ESC-50 kapi" if kat == "door_wood_knock" else "ESC-50 ev sesi (12)")
        elif kat in ESC50_EK:    sinif, grup = "arka_plan", "ESC-50 ek (15)"
        else: continue
        if anahtar in dogrulama:                   disari("dogrulama klibi"); continue
        if kat == "door_wood_knock" and s["src_file"] in fsd_kapi:
            disari("ESC-50 kapi, FSD50K'da cifti var"); continue        # ayni kayit: ESC-50 kopyasi atilir
        l.append(Kaynak(esc / "audio" / s["filename"], sinif, anahtar, grup, None, False))

    for p in sorted((VERI / "FSD50K_secim").glob("*/*.mp3")):
        k, fid = p.parent.name, p.stem
        if k in ATLA_KLASOR: continue
        anahtar = ALARM_AILE.get(fid, f"fs{fid}") if k == "alarm" else f"fs{fid}"
        if anahtar in dogrulama:                   disari("dogrulama klibi"); continue
        sinif, grup, taraf = k, f"FSD50K {k}", None
        if k == "kapi_zili" and fid in zil_cikar:  disari("zil temizligi (cikar)"); continue
        if k == "kapi_calma" and fid in kapi_karar:
            karar = kapi_karar[fid]
            if karar == "arka_plan":               sinif, grup = "arka_plan", "FSD50K kapi -> arka plan"
            elif karar == "arka_plan_egitime":     sinif, grup, taraf = "arka_plan", "FSD50K kapi -> arka plan", "train"
        l.append(Kaynak(p, sinif, anahtar, grup, taraf, False))

    for p in sorted((VERI / "freesound_alarm").glob("*.mp3")):
        anahtar = ALARM_AILE.get(p.stem, f"fs{p.stem}")
        if anahtar in dogrulama:                   disari("dogrulama klibi"); continue
        l.append(Kaynak(p, "alarm", anahtar, "Freesound alarm", None, False))

    ab = VERI / "FSD50K_arka_plan"                 # 935 klip; 7 Aralik incelemesi: hepsi kalir
    for s in csv.DictReader(open(ab / "indirilen.csv", encoding="utf-8")):
        p = next((ab / s["klasor"]).glob(f"{s['freesound_id']}.*"), None)
        if p is None:                              disari("FSD50K arka plan dosyasi yok"); continue
        l.append(Kaynak(p, "arka_plan", f"fs{s['freesound_id']}", "FSD50K arka plan (935)", None, False))

    cv = VERI / "common_voice_tr"                  # taraf = secim.csv grubu; E_dogrudan hep egitim
    for s in csv.DictReader(open(cv / "secim.csv", encoding="utf-8")):
        if s["grup"] != "E_dogrudan": continue
        l.append(Kaynak(cv / "secilen" / "E_dogrudan" / s["dosya"], "arka_plan",
                        f"cv_{s['client_id'][:16]}", "Common Voice E_dogrudan", "train", False))

    for p in sorted(Y.KAYIT_EGITIM.glob("kayit_*.wav")):   # YALNIZ Kayitlar\egitim
        test_korumasi(p)
        l.append(Kaynak(p, None, f"kendi_{p.stem}", "kendi kayit", "train", True))
    return l, disarida

def kendi_pencereler(yol):
    """Kendi kaydin etiketli pencereleri -> [(bas_sn, sinif)]. Denge (v2.35): arka plan ve kapi 1 sn,
    alarm ve zil 0,5 sn aralikla (internet verisiyle ayni); belirsiz/isaret/disari girmez."""
    et = Path(str(yol)[:-4] + "_etiket.csv")
    test_korumasi(et)
    out = []
    for r in csv.DictReader(open(et, encoding="utf-8")):
        e = r["etiket"]
        if e in GIRMEZ_ETIKET: continue
        if e in ADIM_SINIF and int(r["pencere"]) % 2: continue          # 1 sn aralik: tek numarali pencereler atlanir
        out.append((float(r["bas_sn"]), e))
    return out

# Kapi: "parcada vurus olmali" (v2.21, v2.35). etiketle.py --vurus ile AYNI olcu: 10 ms cerceve, 100 Hz suzgecle
# (yalniz analiz), cerceve hem klibin tabanindan (%20'lik dilim) >= VURUS_TABAN dB yuksek hem de onceki 0,5 sn'nin
# medyanina gore >= VURUS_SICRAMA dB ziplamis -> vurus. Klibin basindan once sessizlik varsayilir (internet klipleri
# cogu zaman tam vurusla basliyor; etiketle'de ilk 50 ms ziplayamiyordu).
# KARAR (kullanici, 8 Aralik): sessiz olmayan ama vurussuz kapi pencereleri ATILIR (hicbir sinifa girmez; arka plana
# konmaz). 8 Aralik olcumu: 357 internet kapi klibi, 1.573 pencere -> 469 sessiz, 1.031 vuruslu, 73 vurussuz (atilan);
# vurus penceresi olmayan klip 0. Kapida sorun cikarsa ilk bakilacak yer (Gunluk 17).
VURUS_TABAN, VURUS_SICRAMA = 15.0, 10.0

def vurus_cerceveleri(x):
    """x (16 kHz) -> her 10 ms cercevenin vurus olup olmadigi (bool dizisi)."""
    from scipy.signal import lfilter
    y = lfilter(*hpf_katsayi(100), x)
    n = FS // 100
    m = len(y) // n
    db = 10 * np.log10(np.mean(y[:m * n].reshape(m, n) ** 2, axis=1) + 1e-12)
    taban = float(np.percentile(db, 20))
    onceki = np.concatenate([np.full(50, taban), db])        # klipten once 0,5 sn taban seviyesi
    onc = np.array([np.median(onceki[i:i + 50]) for i in range(m)])
    return (db >= taban + VURUS_TABAN) & (db - onc >= VURUS_SICRAMA)

def sure_sn(p):
    """Dosyanin suresi (yalniz baslik). soundfile yoksa: WAV -> wave modulu, digerleri -> ffprobe."""
    if str(p).lower().endswith(".wav"):
        import wave
        with wave.open(str(p)) as w: return w.getnframes() / w.getframerate()
    try:
        import soundfile as sf
        return sf.info(str(p)).duration
    except ImportError:
        o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True).stdout
        return float(o)

def pencere_sayisi(sure, adim_sn):
    """range(0, len - PENCERE + 1, adim) ile ayni; 1 sn'den kisa klip sona sifir eklenip 1 pencere."""
    return 1 if sure <= 1 else int((sure - 1) / adim_sn + 1e-9) + 1

def on_sayim():
    """Dosya YAZMADAN: sinif x taraf x kaynak grubu -> dosya, dakika, pencere.
    Hedef seslerde sessiz pencereler atilmadan sayilir -> ust sinir (uretimde daha az)."""
    kaynaklar, disarida = kaynaklari_topla()
    print("Kaynak dosya:", len(kaynaklar))
    t = {}
    for i, k in enumerate(kaynaklar, 1):
        if k.kendi:
            for _, e in kendi_pencereler(k.yol):
                d = t.setdefault((e, "train", "kendi kayit"), [set(), 0.0, 0])
                d[0].add(k.yol.name); d[2] += 1; d[1] += ADIM_SINIF.get(e, ADIM) / FS
            continue
        sure = sure_sn(k.yol)
        taraf = k.taraf or bolum(k.anahtar, k.sinif)
        d = t.setdefault((k.sinif, taraf, k.grup), [set(), 0.0, 0])
        d[0].add(k.yol.name); d[1] += sure; d[2] += pencere_sayisi(sure, ADIM_SINIF.get(k.sinif, ADIM) / FS)
        if i % 300 == 0: print(f"  {i}/{len(kaynaklar)}", flush=True)
    cikti = Y.OLCUMLER / "faz6_v5" / "on_sayim.csv"
    cikti.parent.mkdir(parents=True, exist_ok=True)
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sinif", "taraf", "grup", "dosya", "dakika", "pencere"])
        for (s, tr, g), (ds, dk, n) in sorted(t.items()):
            w.writerow([s, tr, g, len(ds), f"{dk / 60:.1f}", n])
    print(f"\nDisarida birakilan: {disarida}\nTablo: {cikti}")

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
    import soundfile as sf, soxr
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != FS:
        x = soxr.resample(x, sr, FS, quality="HQ")
    return x.astype(np.float32)

# v5 seviye (Dokuman v2.35, toplu liste A.9): internet HEDEF klipleri (alarm, zil, kapi) daha genis aralikta -
# alt uc uzak/kisik ses (Model2'nin seviye bagimliligi), ust uc yuksek alarm. Kaynaksiz baslangic degeri.
# Internet arka plani TEPE_ARALIK'ta kalir; kendi kayitlarin seviyesi DEGISMEZ.
TEPE_HEDEF = (-40, -1)

def internet_parcalari(k):
    """Internet klibi -> [(no, parca)], sayac. Sira: 16 kHz -> 30 Hz suzgec -> (kisa ise) sona sifir ->
    vurus cerceveleri (kapi) -> seviye -> 1 sn pencereler -> sessiz (hedef) ve vurussuz (kapi) atilir."""
    from scipy.signal import lfilter
    say = {"sessiz": 0, "vurussuz": 0, "sifir": 0}
    x = oku_16k(k.yol)
    if HPF_HZ > 0:
        x = lfilter(*hpf_katsayi(HPF_HZ), x).astype(np.float32)
    if len(x) < PENCERE:                                  # pencereden kisa -> sona sessizlik (v2.35: oda sesi yok)
        x = np.pad(x, (0, PENCERE - len(x)))
    tepe = np.max(np.abs(x))
    if tepe < 1e-6:
        return [], say
    vurus = vurus_cerceveleri(x) if k.sinif == "kapi_calma" else None   # seviyeden bagimsiz (goreli dB)
    rng = np.random.default_rng(zlib.crc32(k.anahtar.encode() + k.yol.name.encode()))
    x = x / tepe * 10 ** (rng.uniform(*(TEPE_HEDEF if k.sinif in HEDEF else TEPE_ARALIK)) / 20)
    bas = range(0, len(x) - PENCERE + 1, ADIM_SINIF.get(k.sinif, ADIM))
    db = 20 * np.log10(np.array([np.sqrt(np.mean(x[b:b + PENCERE] ** 2)) + 1e-12 for b in bas]))
    out = []
    for n, (b, d) in enumerate(zip(bas, db)):
        if k.sinif in HEDEF and d < db.max() - SESSIZ_DB:
            say["sessiz"] += 1; continue
        if vurus is not None and not vurus[b // 160:(b + PENCERE) // 160].any():
            say["vurussuz"] += 1; continue                # karar 8 Aralik: atilir (arka plana konmaz)
        parca = np.clip(x[b:b + PENCERE], -1, 1)
        if np.max(np.abs(parca)) < 0.5 / 32768:           # dijital sessizlik (16 bite yazilinca tamamen 0): mikrofon
            say["sifir"] += 1; continue                   # boyle ses uretmez; Edge Impulse kopyalari reddeder
                                                          # (8 Aralik: once suzgecli float'ta bakiliyordu -> 146 sifir dosya kaciyordu)
        out.append((n, parca))
    return out, say

def kendi_parcalari(k):
    """Kendi kayit -> [(sinif, no, parca)]. 30 Hz suzgec butun kayda (cihazdaki gibi surekli), seviye DEGISMEZ.
    Hedef pencereler oldugu gibi kalir (Bulgu 1 -> C); no = etiket dosyasindaki pencere numarasi."""
    import soundfile as sf
    from scipy.signal import lfilter
    x, sr = sf.read(str(k.yol), dtype="float32", always_2d=True)
    if sr != FS: sys.exit(f"DUR: kendi kayit {FS} Hz degil: {k.yol} ({sr} Hz)")
    x = x.mean(axis=1)
    if HPF_HZ > 0:
        x = lfilter(*hpf_katsayi(HPF_HZ), x).astype(np.float32)
    out = []
    for bas_sn, e in kendi_pencereler(k.yol):
        b = int(round(bas_sn * FS))
        parca = x[b:b + PENCERE]
        if len(parca) < PENCERE: sys.exit(f"DUR: etiket kaydin disina tasiyor: {k.yol.name} {bas_sn} sn")
        out.append((e, int(round(bas_sn * 2)), np.clip(parca, -1, 1)))
    return out

# --- Karistirmalar (toplu liste A.11-A.12; kullanici karari 8 Aralik aksam) ---
# YALNIZ egitim tarafi, YALNIZ internet klipleri; test tarafina ve kendi kayitlara dokunulmaz.
# YERINE: karisan pencere temiz haliyle degisir (sayilar ayni kalir). Alarm/zil: asagidaki DUZELTME (kaplama + 2'de 1);
# Common Voice: her 4 pencereden biri (no % 4 == 2). Alarm/zil pencereleri 0,5 sn kaydigi icin karisan pencerenin temiz
# sesi iki komsu pencerede durur (kaybolmaz).
#  - alarm / zil: yarisi Common Voice konusmasi, yarisi ev sesiyle; hedef 5-15 dB baskin (kaynaksiz baslangic).
#  - Common Voice (arka plan): ev sesiyle; konusma 0-10 dB baskin -> "gurultu icinde konusma".
# Ev sesi havuzu: konusma ICERMEYEN egitim tarafi klipler - FSD50K arka plan yalniz ev_/hava_/hayvan_ siniflari,
# insan sesi (Human_voice) etiketi ya da baslik/aciklama/etiketlerinde konusma kelimesi olanlar disarida;
# ESC-50'den insan sesi kategorileri disarida. Sessize yakin gurultu kesiti secilmez.
KARISIM_SNR = {"hedef": (5, 15), "konusma": (0, 10)}
KARISIM_SINIF = {"alarm", "kapi_zili"}
ESC50_INSAN = {"laughing", "coughing", "sneezing", "breathing", "snoring"}
KONUSMA_KELIME = re.compile(r"\b(speech|speak\w*|talk\w*|voices?|vocal\w*|conversation|people|person|man|woman|men|"
                            r"women|child\w*|kids?|crowd|chatter\w*|laugh\w*|sing|singing|singer|says?|saying|said|"
                            r"words?|shout\w*|yell\w*|whisper\w*)\b", re.I)

# DUZELTME (8 Aralik aksam, kullanici onayi): hedef penceresinin bir kismi bos olabilir (T3 / bip araliklari) -> karistirinca
# o kisim "alarm" etiketli duz konusma olur ("konusma = alarm" riski). Bu yuzden hedef sesler YALNIZ hedefin pencerenin
# >= KARISIM_KAPLAMA'sinda caldigi pencerelerde karisir (10 ms cerceve, pencerenin en guclu cercevesinden 20 dB icinde).
# Uygun pencerelerin 2'de 1'i (tek numaralilar) karisir: komsulari (cift) temiz -> temiz ses kaybolmaz.
# Olcum (8 Aralik): egitim internet alarm 632 pencere, 247'si (%39) uygun; zil 522, 365'i (%70) uygun.
# IZLENECEK: dogrulamada alarm/zil + konusma davranisi (Gunluk 17).
KARISIM_KAPLAMA = 0.8

def kaplama(parca):
    """Hedefin caldigi pay: 10 ms cercevelerin kaci pencerenin en guclu cercevesinden 20 dB icinde."""
    f = 10 * np.log10(np.mean(parca[:PENCERE].reshape(-1, FS // 100) ** 2, axis=1) + 1e-20)
    return float(np.mean(f >= f.max() - 20))

def karisir_mi(k, taraf, n, parca):
    if taraf != "train" or k.kendi: return None
    if k.sinif in KARISIM_SINIF:
        return "hedef" if n % 2 == 1 and kaplama(parca) >= KARISIM_KAPLAMA else None
    if k.grup.startswith("Common Voice") and n % 4 == 2: return "konusma"
    return None

def gurultu_havuzu(kaynaklar):
    """-> {"konusma": [Kaynak], "ev": [Kaynak]} (yalniz egitim tarafi internet klipleri)."""
    import json
    ham = VERI / "FSD50K"
    sec = {r["freesound_id"]: r for r in csv.DictReader(open(VERI / "FSD50K_arka_plan" / "secim.csv", encoding="utf-8"))}
    info = {}
    for f in ("dev", "eval"):
        info.update(json.load(open(ham / "FSD50K.metadata" / f"{f}_clips_info_FSD50K.json", encoding="utf-8")))
    esc_kat = {s["filename"]: s["category"] for s in csv.DictReader(open(VERI / "ESC-50-master" / "meta" / "esc50.csv", encoding="utf-8"))}
    h = {"konusma": [], "ev": []}
    for k in kaynaklar:
        if k.kendi or (k.taraf or bolum(k.anahtar, k.sinif)) != "train": continue
        if k.grup.startswith("Common Voice"): h["konusma"].append(k)
        elif k.grup.startswith("FSD50K arka plan"):
            r, j = sec[k.yol.stem], info.get(k.yol.stem, {})
            metin = " ".join([j.get("title", ""), j.get("description", ""), " ".join(j.get("tags", []))])
            if (r["klasor"].startswith(("ev_", "hava_", "hayvan_")) and "Human_voice" not in r["fsd50k_etiketler"]
                    and not KONUSMA_KELIME.search(metin)): h["ev"].append(k)
        elif k.grup.startswith("ESC-50") and k.sinif == "arka_plan" and esc_kat[k.yol.name] not in ESC50_INSAN:
            h["ev"].append(k)
    return h

_ONBELLEK = {}
def gurultu_sinyali(k):
    """Gurultu klibi: 16 kHz + 30 Hz suzgec (hedefle ayni yol). Kucuk onbellek."""
    if k.yol not in _ONBELLEK:
        from scipy.signal import lfilter
        x = oku_16k(k.yol)
        if HPF_HZ > 0: x = lfilter(*hpf_katsayi(HPF_HZ), x).astype(np.float32)
        if len(_ONBELLEK) > 200: _ONBELLEK.clear()
        _ONBELLEK[k.yol] = x
    return _ONBELLEK[k.yol]

def karistir(parca, tur, havuz, rng):
    """parca + gurultu (rastgele klip, rastgele 1 sn kesit; sessize yakin kesit atlanir) -> (karisim, bilgi)."""
    rms = lambda v: float(np.sqrt(np.mean(v ** 2))) + 1e-12
    havuz_adi = ("konusma" if rng.random() < 0.5 else "ev") if tur == "hedef" else "ev"
    for _ in range(20):
        g = havuz[havuz_adi][rng.integers(len(havuz[havuz_adi]))]
        x = gurultu_sinyali(g)
        if len(x) < PENCERE: continue
        tepe_rms = max(rms(x[b:b + PENCERE]) for b in range(0, len(x) - PENCERE + 1, ADIM))
        b = int(rng.integers(0, len(x) - PENCERE + 1))
        kesit = x[b:b + PENCERE]
        if rms(kesit) < tepe_rms * 10 ** (-SESSIZ_DB / 20): continue          # sessize yakin kesit
        snr = rng.uniform(*KARISIM_SNR[tur])
        y = parca + kesit * (rms(parca) / rms(kesit)) * 10 ** (-snr / 20)
        t = np.max(np.abs(y))
        if t > 10 ** (-1 / 20): y = y / t * 10 ** (-1 / 20)                     # kirpma yerine -1 dBFS'e indir
        return y.astype(np.float32), (havuz_adi, g.yol.name, b, round(b / FS, 2), round(snr, 2))
    raise RuntimeError("uygun gurultu kesiti bulunamadi")

# --- v5.2: fan ek kopyasi (Faz 6b) ---
FAN_KAYIT_ON = "kayit_fan_"          # Kayitlar\egitim\kayit_fan_*.wav (yalniz egitim; test/dogrulama okunmaz)
FAN_KIRP_SN = 5                      # etiketle.py --arka-plan ile ayni: bas/son 5 sn "disari"
FAN_SNR = (5, 15)                    # hedef fandan bu kadar dB baskin (KARISIM_SNR["hedef"] ile ayni)

def fan_havuzu():
    """-> [(dosya adi, 30 Hz suzgecli sinyal, tepe pencere RMS)] egitim fan kayitlari, bas/son FAN_KIRP_SN atilmis."""
    import soundfile as sf
    from scipy.signal import lfilter
    rms = lambda v: float(np.sqrt(np.mean(v ** 2))) + 1e-12
    h = []
    for p in sorted(Y.KAYIT_EGITIM.glob(FAN_KAYIT_ON + "*.wav")):
        test_korumasi(p)
        x, sr = sf.read(str(p), dtype="float32", always_2d=True)
        if sr != FS: sys.exit(f"DUR: fan kaydi {FS} Hz degil: {p}")
        x = x.mean(axis=1)
        if HPF_HZ > 0: x = lfilter(*hpf_katsayi(HPF_HZ), x).astype(np.float32)
        x = x[FAN_KIRP_SN * FS: len(x) - FAN_KIRP_SN * FS]
        h.append((p.name, x, max(rms(x[b:b + PENCERE]) for b in range(0, len(x) - PENCERE + 1, ADIM))))
    if not h: sys.exit("DUR: egitim fan kaydi bulunamadi")
    return h

def fan_kopyasi_mi(k, taraf, n, parca):
    """Karistirmaya uygun ama temiz kalan (cift numarali) internet alarm/zil penceresi -> fan ek kopyasi."""
    return (taraf == "train" and not k.kendi and k.sinif in KARISIM_SINIF and n % 2 == 0
            and kaplama(parca) >= KARISIM_KAPLAMA)

def fan_karistir(parca, havuz, rng):
    """parca + rastgele fan kesiti (sessize yakin kesit atlanir), hedef FAN_SNR dB baskin -> (karisim, bilgi)."""
    rms = lambda v: float(np.sqrt(np.mean(v ** 2))) + 1e-12
    for _ in range(20):
        sure = np.array([len(x) for _, x, _ in havuz], float)              # kayit suresiyle orantili secim (esit secim
        ad, x, tepe_rms = havuz[rng.choice(len(havuz), p=sure / sure.sum())]  # 1 dk'lik tam guc kaydini %30'a cikariyordu)
        b = int(rng.integers(0, len(x) - PENCERE + 1))
        kesit = x[b:b + PENCERE]
        if rms(kesit) < tepe_rms * 10 ** (-SESSIZ_DB / 20): continue
        snr = rng.uniform(*FAN_SNR)
        y = parca + kesit * (rms(parca) / rms(kesit)) * 10 ** (-snr / 20)
        t = np.max(np.abs(y))
        if t > 10 ** (-1 / 20): y = y / t * 10 ** (-1 / 20)                     # kirpma yerine -1 dBFS'e indir
        return y.astype(np.float32), ("fan", ad, b + FAN_KIRP_SN * FS, round(b / FS + FAN_KIRP_SN, 2), round(snr, 2))
    raise RuntimeError("uygun fan kesiti bulunamadi")

def main(deneme=False):
    """v5 uretimi. deneme=True: her kaynak grubundan ilk DENEME_N dosya -> Olcumler\\faz6_v5\\deneme_uretim
    (kontrol icin; hazir_v5'e dokunmaz). Cikti: train\\, test\\, ozet.csv, atilan.csv, karisim.csv."""
    import soundfile as sf
    cikti = Y.OLCUMLER / "faz6_v5" / "deneme_uretim" if deneme else CIKTI
    if cikti.exists() and any(cikti.iterdir()):
        sys.exit(f"DUR: cikti klasoru bos degil: {cikti} (eski parcalarla karismasin; once sil/tasi)")
    for b in ("train", "test"):
        (cikti / b).mkdir(parents=True, exist_ok=True)
    kaynaklar, disarida = kaynaklari_topla()
    if deneme:
        secilen, sayac = [], {}
        for k in kaynaklar:
            sayac[k.grup] = sayac.get(k.grup, 0) + 1
            if sayac[k.grup] <= DENEME_N or (k.kendi and k.yol.stem in DENEME_KENDI): secilen.append(k)
        kaynaklar = secilen
    havuz = gurultu_havuzu(kaynaklari_topla()[0])          # deneme kipinde de butun havuz
    fan = fan_havuzu()                                    # v5.2
    print("Fan havuzu:", ", ".join(f"{a} {len(x) / FS:.0f} sn" for a, x, _ in fan), flush=True)
    print("Kaynak dosya:", len(kaynaklar), "| gurultu havuzu: konusma", len(havuz["konusma"]), "ev", len(havuz["ev"]), flush=True)
    ozet, atilan, hatalar, karisim = {}, {}, [], []
    gorunmez = {r["dosya"] + ".wav" for r in _karar_oku("gorunmez_parcalar.csv") if r["karar"] == "cikar"}   # v5.1
    def yaz(sinif, taraf, grup, ad, parca):
        if taraf == "train" and ad in gorunmez:
            atilan[(sinif, "gorunmez parca (v5.1)")] = atilan.get((sinif, "gorunmez parca (v5.1)"), 0) + 1
            return
        sf.write(str(cikti / taraf / ad), parca, FS, subtype="PCM_16")
        ozet[(sinif, taraf, grup)] = ozet.get((sinif, taraf, grup), 0) + 1
    for i, k in enumerate(kaynaklar, 1):
        try:
            if k.kendi:
                for e, n, parca in kendi_parcalari(k):
                    yaz(e, "train", k.grup, f"{e}.{k.anahtar}.{n:04d}.wav", parca)
            else:
                taraf = k.taraf or bolum(k.anahtar, k.sinif)
                parcalar, say = internet_parcalari(k)
                for n, parca in parcalar:
                    ad = f"{k.sinif}.{k.anahtar}_{k.yol.stem}.{n:03d}.wav"
                    tur = karisir_mi(k, taraf, n, parca)
                    if not tur and fan_kopyasi_mi(k, taraf, n, parca) and ad not in gorunmez:   # v5.2: ek kopya
                        ad_f = ad[:-4] + ".fan.wav"
                        parca_f, bilgi = fan_karistir(parca, fan, np.random.default_rng(zlib.crc32(ad_f.encode())))
                        karisim.append([ad_f, k.sinif, *bilgi])
                        yaz(k.sinif, taraf, "fan ek kopyasi (v5.2)", ad_f, parca_f)
                    if tur:
                        parca, bilgi = karistir(parca, tur, havuz, np.random.default_rng(zlib.crc32(ad.encode())))
                        karisim.append([ad, k.sinif, *bilgi])
                    yaz(k.sinif, taraf, k.grup, ad, parca)
                for s, v in say.items():
                    if v: atilan[(k.sinif, s)] = atilan.get((k.sinif, s), 0) + v
        except SystemExit:
            raise
        except Exception as e:
            hatalar.append(f"{k.yol} ({e})"); print("  okunamadi:", k.yol.name, e, flush=True)
        if i % 200 == 0: print(f"  {i}/{len(kaynaklar)}", flush=True)
    with open(cikti / "ozet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sinif", "taraf", "grup", "parca_1sn"])
        for key in sorted(ozet): w.writerow([*key, ozet[key]])
    with open(cikti / "karisim.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["dosya", "sinif", "gurultu_turu", "gurultu_dosyasi", "gurultu_bas_ornek", "gurultu_bas_sn", "snr_db"])
        w.writerows(karisim)
    with open(cikti / "atilan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sinif", "neden", "pencere"])
        for key in sorted(atilan): w.writerow([*key, atilan[key]])
        for neden, v in sorted(disarida.items()): w.writerow(["(kaynak)", neden, v])
        for h in hatalar: w.writerow(["(okunamadi)", h, 1])
    print(f"\nBitti -> {cikti}  (okunamayan: {len(hatalar)})")
    for s in sorted({key[0] for key in ozet}):
        tr = sum(v for key, v in ozet.items() if key[0] == s and key[1] == "train")
        te = sum(v for key, v in ozet.items() if key[0] == s and key[1] == "test")
        print(f"  {s:11s} train={tr:6d}  test={te:5d}")
    print("Atilan pencereler:", {f"{a}/{b}": v for (a, b), v in sorted(atilan.items())})

DENEME_N = 3                                                  # deneme uretimi: her gruptan ilk 3 dosya
DENEME_KENDI = {"kayit_B1_egitim_yakin", "kayit_F1_ana_kapi_ic"}   # + hedef sesli iki kendi kayit

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--say", action="store_true", help="on sayim: dosya yazmadan sinif/kaynak sayimi")
    ap.add_argument("--deneme", action="store_true", help="kucuk deneme uretimi -> Olcumler\\faz6_v5\\deneme_uretim")
    a = ap.parse_args()
    if a.say: on_sayim()
    else: main(deneme=a.deneme)
