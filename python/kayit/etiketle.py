"""Cihaz kaydini calma listesinin zaman cizelgesiyle hizalayip 1 sn'lik pencereleri etiketler (Faz 3, Dokuman v2.14).

Kullanim:  python etiketle.py <kayit.wav> <liste_<kume>.csv>        (telefondan calma listesi)
           python etiketle.py --vurus <kayit.wav> [--grup N]          (gercek kapi; N = vurdugun grup sayisi)
           python etiketle.py --arka-plan <kayit.wav> [--kirp SN]     (konusma / sessizlik / gundelik: hepsi arka plan)
Cikti:     <kayit>_etiket.csv  (kaydin yaninda): pencere, bas_sn, bit_sn, etiket, klip_no, kaynak
           <kayit>_olaylar.csv (olc.py icin): her klip / vurus grubu / isaret + olcum kapsami (kayit zamaninda)
           + ekrana kalite raporu  (--vurus: ayrica <kayit>_vurus.png)

Nasil:
 1. Isaret (klaket) sablonu kayitta aranir (100 Hz alti atilmis sinyalde, normalize capraz iliski).
    (Bu dosyadaki 100 Hz suzgec YALNIZ ANALIZ icin: isaret arama, vurus bulma - esikler bununla turetildi.
     Cihaz zincirindeki suzgecten (hpf.h, v2.17: 30 Hz) bagimsizdir.)
    Baslangic: kaydin tamaminda en guclu eslesme. Bitis: beklenen yerin +-3 sn civarinda.
 2. Iki isaret arasindaki sure / listedeki sure = saat orani (telefon <-> kart saat farki); her klip
    kayit zamanina bu oranla tasinir.
 3. Pencereler (1 sn, 0,5 sn kaydirma; PC calistiricisi ve kartla ayni) etiketlenir:
    - klibin icinde ve klibin "aktif" (ses olan) bir araligina degiyorsa -> klibin sinifi
    - klibin icinde ama sessiz kismda, ya da klip sinirina tasiyorsa -> belirsiz (olcume girmez)
    - klip bittikten sonraki 1 sn (yanki / telefonun kuyrugu) -> belirsiz
    - klipler arasi sessizlik -> arka_plan
    - isaretin cevresi -> isaret, ilk isaretten once / son isaretten sonra -> disari (olcume girmez)

--vurus (v2.16): calma listesi olmayan gercek kapi kaydi. 10 ms cercevelerde (100 Hz suzgecli) bir cerceve
    hem oda tabanindan (kaydin %20'lik dilimi) en az TABAN_PAY dB yuksekse hem de ONCEKI 0,5 SN'NIN MEDYANINA
    gore en az SICRAMA dB ziplamissa VURUS. Esikler KENDI eski kayitlarimizdan (Kayitlar\tani_deneme\noise_floor
    + tani kayitlari A-E) olculdu: vuruslar tabandan 29-44 dB yuksek, medyana gore sicrama 26-44 dB;
    sessiz odada medyana gore en buyuk sicrama 7,9 dB, en yuksek cerceve taban + 17 dB.
    (2 Aralik: ilk surum "onceki 30 ms'nin en yuksegi"ne gore olcuyordu; zemini hizla dalgalanan kayitlarda
    (cerceveler -65 ile -45 dBFS arasinda; sonradan eski bir USB kablosunun urettigi uguultu oldugu anlasildi)
    hafif vuruslar o ziplamayi yapamadi -> medyan dalgalanmaya karsi saglam. Esik 12 -> 10 dB degisikligi,
    bir test kaydinda hafif vuruslarin kacirildigi GORULDUKTEN sonra yapildi; bu yalniz etiketleme aracinin
    ayaridir (olculen model ve karar kurali degismedi). 10 dB'in dayanagi yine test disi sayi: 7,9 dB + 2 dB pay.)
    Grup = seviyenin taban + TABAN_PAY ustunde kaldigi bolgeler (GRUP_ARA sn'den kisa bosluklar birlesir), icinde
    en az bir vurus (ziplama) olan = bir olay. (Hizli "tak-tak-tak"ta ilk vurusun yankisi sesi yuksek tuttugu icin
    sonraki vuruslar ziplama yapmaz; grubun sonu bu yuzden seviyeden bulunur.) Pencere: grubun ses olan (esik
    ustu) kismina degiyorsa -> kapi_calma, grubun icinde ama esik alti / grup sonrasi 1 sn -> belirsiz,
    digerleri -> arka_plan, bas/son kirpma -> disari.
    Konusma da ziplama yapar: kayit sirasinda konusulmaz. Grup sayisi kullanicinin vurdugu sayiyla karsilastirilir.
--arka-plan (v2.16): butun pencereler arka_plan (bas/son kirpma -> disari).
"""
import csv, sys
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import lfilter, fftconvolve

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
from veri_hazirlama import hazirla as H
from calma_listesi import isaret

FS = H.FS
PEN, ADIM = 1.0, 0.5
KUYRUK = 1.0
TABAN_PAY, SICRAMA, GRUP_ARA = 15.0, 10.0, 1.5     # --vurus esikleri (yukaridaki gerekce; SICRAMA medyana gore,
                                                    # sessiz odanin en buyugu 7,9 dB -> 2 dB pay; 2 Aralik: 12 -> 10, yukaridaki nota bak)
KIRP_BAS, KIRP_SON = 10.0, 3.0                      # --vurus / --arka-plan: kurulum (yerine gecme) ve bitis payi

def hizala(y, sablon):
    """Normalize capraz iliski: her konum icin [-1, 1]. (Basit ve saglam: enerji ile bolunmus eslesme.)"""
    c = fftconvolve(y, sablon[::-1], mode="valid")
    e = np.sqrt(fftconvolve(y ** 2, np.ones(len(sablon)), mode="valid").clip(1e-12)) * np.sqrt(np.sum(sablon ** 2))
    return c / e

def oku(kayit):
    x, sr = sf.read(str(kayit), dtype="float32")
    if sr != FS or x.ndim != 1: raise SystemExit("Kayit 16 kHz mono olmali (kaydet.py ciktisi).")
    return x

def yaz(kayit, satirlar, olaylar):
    say = {}
    for r in satirlar: say[r["etiket"]] = say.get(r["etiket"], 0) + 1
    cikti = kayit.with_name(kayit.stem + "_etiket.csv")
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0])); w.writeheader(); w.writerows(satirlar)
    oc = kayit.with_name(kayit.stem + "_olaylar.csv")
    with open(oc, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["no", "sinif", "bas_sn", "bit_sn", "ilk_ses_sn", "kaynak"])
        w.writeheader(); w.writerows(olaylar)
    print("Pencere etiketleri:", ", ".join(f"{k} {v}" for k, v in sorted(say.items())))
    print(f"-> {cikti}\n-> {oc}")

def pencere_sayisi(x): return int((len(x) / FS - PEN) / ADIM) + 1

def liste_modu(kayit, cz):
    x = oku(kayit)
    sat = list(csv.DictReader(open(cz, encoding="utf-8")))
    for r in sat: r["bas"], r["bit"] = float(r["bas"]), float(r["bit"])
    isr = [r for r in sat if r["sinif"] == "isaret"]
    klip = [r for r in sat if r["sinif"] != "isaret"]

    y = lfilter(*H.hpf_katsayi(100), x)                       # alt uguultu eslesmeyi bozmasin
    s = isaret()
    c = hizala(y, s)
    aralik = isr[1]["bas"] - isr[0]["bas"]
    son = len(c) - int(aralik * 0.998 * FS)                   # baslangic, bitis isareti kayda sigacak yerde aranir
    if son <= 0: raise SystemExit("Kayit calma listesinden kisa: iki isaret de kayitta olamaz.")
    i0 = int(np.argmax(c[:son])); t0 = i0 / FS; g0 = c[i0]
    beklenen = t0 + aralik
    a, b = int((beklenen - 3) * FS), int((beklenen + 3) * FS)
    if a < 0 or b > len(c):
        raise SystemExit(f"Bitis isaretinin beklendigi yer ({beklenen:.1f} sn) kaydin disinda: kayit erken mi bitti? (kayit {len(x)/FS:.1f} sn)")
    i1 = a + int(np.argmax(c[a:b])); t1 = i1 / FS; g1 = c[i1]

    def belirginlik(i, a_, b_):
        """tepe / (tepenin +-0,1 sn disindaki en buyuk deger) - telefon + yanki puani dusurur, belirginlik dusurmez"""
        m = c[a_:b_].copy(); k = i - a_; m[max(0, k - FS // 10):k + FS // 10] = 0
        return c[i] / max(m.max(), 1e-6)
    b0, b1 = belirginlik(i0, 0, son), belirginlik(i1, a, b)
    oran = (t1 - t0) / (isr[1]["bas"] - isr[0]["bas"])
    zaman = lambda tl: t0 + (tl - isr[0]["bas"]) * oran      # liste zamani -> kayit zamani

    # --- kalite raporu ---
    tam = np.abs(x * 32768) >= 32767
    print(f"Kayit: {kayit.name}  ({len(x) / FS:.1f} sn)")
    print(f"Baslangic isareti: {t0:7.2f} sn  eslesme {g0:.2f} (belirginlik x{b0:.1f})  |  bitis isareti: {t1:7.2f} sn  eslesme {g1:.2f} (x{b1:.1f})")
    print(f"Saat orani: {oran:.6f}  ({(oran - 1) * 1e6:+.0f} ppm; {abs(oran - 1) * (t1 - t0) * 1000:.0f} ms toplam kayma)")
    uyari = []
    if min(b0, b1) < 2: uyari.append("isaret belirgin degil (tepe, ikinci en iyi eslesmenin 2 katindan az) - hizalama guvenilmez olabilir")
    if abs(oran - 1) > 0.002: uyari.append("saat orani beklenenden cok farkli (> %0,2)")
    if tam.mean() > 1e-4: uyari.append(f"kirpilma: orneklerin %{100 * tam.mean():.3f}'i tavanda (ses fazla yuksek)")

    def db(seg):
        return 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)
    ara_db = []
    for k, r in enumerate(klip):
        bas = zaman(r["bit"]) + KUYRUK
        bit = zaman(klip[k + 1]["bas"]) if k + 1 < len(klip) else zaman(isr[1]["bas"])
        if bit - bas > 1: ara_db.append(db(y[int(bas * FS):int(bit * FS)]))
    zemin = float(np.median(ara_db)) if ara_db else float("nan")
    print(f"Oda tabani (klip aralari, 100 Hz ustu): {zemin:.1f} dBFS")
    print(f"{'sinif':11s} {'klip':>4s} {'tepe medyan':>12s} {'SNR medyan':>11s}  (aktif kisim RMS - oda tabani)")
    for s_ in ("alarm", "kapi_zili", "kapi_calma"):
        tepe, snr = [], []
        for r in klip:
            if r["sinif"] != s_: continue
            seg = x[int(zaman(r["bas"]) * FS):int(zaman(r["bit"]) * FS)]
            if not len(seg): continue
            tepe.append(20 * np.log10(np.max(np.abs(seg)) + 1e-9))
            akt = [tuple(map(float, p.split("-"))) for p in r["aktif"].split("|") if p]
            ys = y[int(zaman(r["bas"]) * FS):int(zaman(r["bit"]) * FS)]
            parc = [ys[int(a_ * oran * FS):int(b_ * oran * FS)] for a_, b_ in akt]
            parc = [p for p in parc if len(p)]
            if parc: snr.append(db(np.concatenate(parc)) - zemin)
        if tepe: print(f"{s_:11s} {len(tepe):4d} {np.median(tepe):10.1f} dBFS {np.median(snr):9.1f} dB")
        if snr and np.median(snr) < 10: uyari.append(f"{s_}: SNR dusuk (< 10 dB) - telefon sesi kisik ya da uzak")

    # --- pencere etiketleri ---
    n = pencere_sayisi(x)
    satirlar = []
    for p in range(n):
        wa, wb = p * ADIM, p * ADIM + PEN
        etiket, no, kaynak = "arka_plan", "", ""
        if wb <= zaman(isr[0]["bas"]) - 0.5 or wa >= zaman(isr[1]["bit"]) + 0.5:
            etiket = "disari"
        elif wb > zaman(isr[0]["bas"]) - 0.5 and wa < zaman(isr[0]["bit"]) + 0.5 or \
             wb > zaman(isr[1]["bas"]) - 0.5 and wa < zaman(isr[1]["bit"]) + 0.5:
            etiket = "isaret"
        else:
            for r in klip:
                ka, kb = zaman(r["bas"]), zaman(r["bit"])
                if wb <= ka or wa >= kb + KUYRUK: continue
                no, kaynak = r["no"], r["kaynak"]
                if wa >= ka and wb <= kb:
                    akt = [tuple(map(float, q.split("-"))) for q in r["aktif"].split("|") if q]
                    deg = any(wa < ka + b_ * oran and wb > ka + a_ * oran for a_, b_ in akt)
                    etiket = r["sinif"] if deg else "belirsiz"
                else:
                    etiket = "belirsiz"
                break
        satirlar.append(dict(pencere=p, bas_sn=f"{wa:.2f}", bit_sn=f"{wb:.2f}", etiket=etiket, klip_no=no, kaynak=kaynak))
    # --- olaylar (olc.py): klipler + isaretler + kapsam (ilk isaretin basi .. son isaretin sonu), kayit zamaninda ---
    olaylar = [dict(no="", sinif="kapsam", bas_sn=f"{zaman(isr[0]['bas']):.3f}", bit_sn=f"{zaman(isr[1]['bit']):.3f}", ilk_ses_sn="", kaynak="")]
    for r in isr:
        olaylar.append(dict(no=r["no"], sinif="isaret", bas_sn=f"{zaman(r['bas']):.3f}", bit_sn=f"{zaman(r['bit']):.3f}", ilk_ses_sn="", kaynak=r["kaynak"]))
    for r in klip:
        akt = [tuple(map(float, q.split("-"))) for q in r["aktif"].split("|") if q]
        ilk = zaman(r["bas"]) + (akt[0][0] * oran if akt else 0)
        olaylar.append(dict(no=r["no"], sinif=r["sinif"], bas_sn=f"{zaman(r['bas']):.3f}", bit_sn=f"{zaman(r['bit']):.3f}",
                            ilk_ses_sn=f"{ilk:.3f}", kaynak=r["kaynak"]))
    yaz(kayit, satirlar, olaylar)
    print("KALITE: " + ("TAMAM" if not uyari else "DIKKAT\n  - " + "\n  - ".join(uyari)))

def cerceve_db(y, n=FS // 100):
    m = len(y) // n
    return 20 * np.log10(np.sqrt(np.mean(y[:m * n].reshape(m, n) ** 2, axis=1)) + 1e-9)

def kirpma(x, kirp_bas, kirp_son):
    sure = len(x) / FS
    if sure < kirp_bas + kirp_son + 5: raise SystemExit(f"Kayit cok kisa ({sure:.1f} sn).")
    return kirp_bas, sure - kirp_son

def kapsam_disi(wa, wb, ka, kb): return wa < ka or wb > kb

def arka_plan_modu(kayit, kirp):
    x = oku(kayit)
    ka, kb = kirpma(x, kirp, kirp)
    y = lfilter(*H.hpf_katsayi(100), x)
    db = cerceve_db(y)
    tam = np.abs(x * 32768) >= 32767
    print(f"Kayit: {kayit.name}  ({len(x) / FS:.1f} sn)  |  olcum araligi {ka:.1f}-{kb:.1f} sn (bas/son {kirp:g} sn kurulum payi)")
    print(f"Oda tabani (10 ms cercevelerin %20'lik dilimi, 100 Hz ustu): {np.percentile(db, 20):.1f} dBFS  |  en yuksek cerceve {db.max():.1f} dBFS")
    satirlar = [dict(pencere=p, bas_sn=f"{p * ADIM:.2f}", bit_sn=f"{p * ADIM + PEN:.2f}",
                     etiket="disari" if kapsam_disi(p * ADIM, p * ADIM + PEN, ka, kb) else "arka_plan", klip_no="", kaynak="")
                for p in range(pencere_sayisi(x))]
    yaz(kayit, satirlar, [dict(no="", sinif="kapsam", bas_sn=f"{ka:.3f}", bit_sn=f"{kb:.3f}", ilk_ses_sn="", kaynak="arka_plan")])
    print("KALITE: " + ("TAMAM" if tam.mean() <= 1e-4 else f"DIKKAT\n  - kirpilma: orneklerin %{100 * tam.mean():.3f}'i tavanda"))

def vurus_modu(kayit, grup_beklenen):
    x = oku(kayit)
    ka, kb = kirpma(x, KIRP_BAS, KIRP_SON)
    y = lfilter(*H.hpf_katsayi(100), x)
    db = cerceve_db(y); n = FS // 100
    taban = float(np.percentile(db, 20))
    onc = np.array([np.median(db[max(0, i - 50):i]) if i > 5 else db[i] for i in range(len(db))])   # onceki 0,5 sn medyani
    ust = db >= taban + TABAN_PAY                           # ses olan cerceveler
    ziplama = ust & (db - onc >= SICRAMA)                    # vurus baslangici
    t_ = np.arange(len(db)) / 100
    bolge = []                                               # esik ustu bolgeler, GRUP_ARA'dan kisa bosluklar birlesik
    for i in np.where(ust & (t_ >= ka) & (t_ <= kb))[0]:
        if bolge and t_[i] - bolge[-1][1] < GRUP_ARA: bolge[-1][1] = t_[i] + 0.01
        else: bolge.append([t_[i], t_[i] + 0.01])
    gruplar = []                                             # (bas, bit, ziplama sayisi)
    for a_, b_ in bolge:
        zi = np.where(ziplama & (t_ >= a_) & (t_ < b_))[0]
        if len(zi): gruplar.append((a_, b_, int(np.sum(np.diff(zi) > 8)) + 1))   # 80 ms'den ayrik ziplamalar
    atlanan = len(bolge) - len(gruplar)
    print(f"Kayit: {kayit.name}  ({len(x) / FS:.1f} sn)  |  olcum araligi {ka:.1f}-{kb:.1f} sn")
    print(f"Oda tabani: {taban:.1f} dBFS  |  esik: taban + {TABAN_PAY:g} dB ve {SICRAMA:g} dB ziplama  |  {len(gruplar)} grup"
          + (f"  ({atlanan} esik ustu bolge ziplamasiz -> vurus sayilmadi, grafikte gri cizgi)" if atlanan else ""))
    uyari = []
    if gruplar:
        print(f"{'grup':>4s} {'bas_sn':>7s} {'sure_sn':>7s} {'ziplama':>7s} {'tepe dBFS':>9s} {'tabandan dB':>11s}")
        for k, (a_, b_, nz) in enumerate(gruplar, 1):
            tp = 20 * np.log10(np.max(np.abs(x[int(a_ * FS):int(b_ * FS)])) + 1e-9)
            print(f"{k:4d} {a_:7.2f} {b_ - a_:7.2f} {nz:7d} {tp:9.1f} {db[int(a_ * 100):int(b_ * 100)].max() - taban:11.1f}")
    if grup_beklenen is not None and grup_beklenen != len(gruplar):
        uyari.append(f"bulunan grup sayisi {len(gruplar)}, senin vurdugun {grup_beklenen} -> grafige bak (vurus kacmis ya da fazladan bulunmus olabilir)")
    tam = np.abs(x * 32768) >= 32767
    if tam.mean() > 1e-4: uyari.append(f"kirpilma: orneklerin %{100 * tam.mean():.3f}'i tavanda")
    satirlar = []
    for p in range(pencere_sayisi(x)):
        wa, wb = p * ADIM, p * ADIM + PEN
        etiket, no = "arka_plan", ""
        if kapsam_disi(wa, wb, ka, kb): etiket = "disari"
        else:
            for k, (ga, gb, _) in enumerate(gruplar, 1):
                if wb <= ga - 0.05 or wa >= gb + KUYRUK: continue
                no = k
                ses = ust[int(max(wa, ga) * 100):int(min(wb, gb) * 100)]
                etiket = "kapi_calma" if (wa < gb and wb > ga and ses.any()) else "belirsiz"
                break
        satirlar.append(dict(pencere=p, bas_sn=f"{wa:.2f}", bit_sn=f"{wb:.2f}", etiket=etiket, klip_no=no, kaynak="vurus" if no else ""))
    olaylar = [dict(no="", sinif="kapsam", bas_sn=f"{ka:.3f}", bit_sn=f"{kb:.3f}", ilk_ses_sn="", kaynak="vurus")]
    for k, (ga, gb, nz) in enumerate(gruplar, 1):
        olaylar.append(dict(no=k, sinif="kapi_calma", bas_sn=f"{ga:.3f}", bit_sn=f"{gb:.3f}", ilk_ses_sn=f"{ga:.3f}", kaynak=f"vurus_grubu_{nz}"))
    yaz(kayit, satirlar, olaylar)
    try:                                                      # kontrol grafigi (matplotlib yoksa atlanir)
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        t = np.arange(len(db)) / 100
        fig, ax = plt.subplots(figsize=(14, 3.5))
        ax.plot(t, db, lw=0.6, color="0.3"); ax.axhline(taban + TABAN_PAY, color="tab:orange", lw=0.8, ls="--", label=f"taban + {TABAN_PAY:g} dB")
        for k, (ga, gb, _) in enumerate(gruplar, 1):
            ax.axvspan(ga, gb, color="tab:blue", alpha=0.3)
            ax.text(ga, db.max() + 1, str(k), fontsize=8, ha="left")
        for a_, b_ in bolge:
            if not any(a_ == g[0] for g in gruplar): ax.axvspan(a_, b_, color="0.5", alpha=0.4)
        ax.axvspan(0, ka, color="0.85"); ax.axvspan(kb, t[-1], color="0.85")
        ax.set_xlabel("sn"); ax.set_ylabel("dBFS (10 ms)"); ax.set_title(f"{kayit.name}: {len(gruplar)} vurus grubu (mavi), gri = olcum disi")
        ax.legend(loc="lower right", fontsize=8); fig.tight_layout()
        png = kayit.with_name(kayit.stem + "_vurus.png"); fig.savefig(png, dpi=110); print(f"-> {png}")
    except ImportError:
        print("(matplotlib yok -> grafik cizilmedi)")
    print("KALITE: " + ("TAMAM" if not uyari else "DIKKAT\n  - " + "\n  - ".join(uyari)))

def main():
    a = sys.argv[1:]
    def secenek(ad, varsayilan=None):
        if ad in a:
            i = a.index(ad); v = a[i + 1]; del a[i:i + 2]; return v
        return varsayilan
    if a and a[0] == "--vurus":
        a.pop(0); g = secenek("--grup")
        if len(a) != 1: raise SystemExit("Kullanim: python etiketle.py --vurus <kayit.wav> [--grup N]")
        vurus_modu(Path(a[0]), int(g) if g else None)
    elif a and a[0] == "--arka-plan":
        a.pop(0); k = float(secenek("--kirp", 5))
        if len(a) != 1: raise SystemExit("Kullanim: python etiketle.py --arka-plan <kayit.wav> [--kirp SN]")
        arka_plan_modu(Path(a[0]), k)
    elif len(a) == 2:
        liste_modu(Path(a[0]), Path(a[1]))
    else:
        raise SystemExit(__doc__)

if __name__ == "__main__":
    main()
