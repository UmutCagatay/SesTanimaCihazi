"""Cihaz kaydini calma listesinin zaman cizelgesiyle hizalayip 1 sn'lik pencereleri etiketler (Faz 3, Dokuman v2.14).

Kullanim:  python etiketle.py <kayit.wav> <liste_<kume>.csv>
Cikti:     <kayit>_etiket.csv  (kaydin yaninda): pencere, bas_sn, bit_sn, etiket, klip_no, kaynak
           + ekrana kalite raporu

Nasil:
 1. Isaret (klaket) sablonu kayitta aranir (100 Hz alti atilmis sinyalde, normalize capraz iliski).
    Baslangic: kaydin tamaminda en guclu eslesme. Bitis: beklenen yerin +-3 sn civarinda.
 2. Iki isaret arasindaki sure / listedeki sure = saat orani (telefon <-> kart saat farki); her klip
    kayit zamanina bu oranla tasinir.
 3. Pencereler (1 sn, 0,5 sn kaydirma; PC calistiricisi ve kartla ayni) etiketlenir:
    - klibin icinde ve klibin "aktif" (ses olan) bir araligina degiyorsa -> klibin sinifi
    - klibin icinde ama sessiz kismda, ya da klip sinirina tasiyorsa -> belirsiz (olcume girmez)
    - klip bittikten sonraki 1 sn (yanki / telefonun kuyrugu) -> belirsiz
    - klipler arasi sessizlik -> arka_plan
    - isaretin cevresi -> isaret, ilk isaretten once / son isaretten sonra -> disari (olcume girmez)
"""
import csv, sys
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import lfilter, fftconvolve

import hazirla as H
from calma_listesi import isaret

FS = H.FS
PEN, ADIM = 1.0, 0.5
KUYRUK = 1.0

def hizala(y, sablon):
    """Normalize capraz iliski: her konum icin [-1, 1]. (Basit ve saglam: enerji ile bolunmus eslesme.)"""
    c = fftconvolve(y, sablon[::-1], mode="valid")
    e = np.sqrt(fftconvolve(y ** 2, np.ones(len(sablon)), mode="valid").clip(1e-12)) * np.sqrt(np.sum(sablon ** 2))
    return c / e

def main():
    if len(sys.argv) < 3: raise SystemExit("Kullanim: python etiketle.py <kayit.wav> <liste.csv>")
    kayit, cz = Path(sys.argv[1]), Path(sys.argv[2])
    x, sr = sf.read(str(kayit), dtype="float32")
    if sr != FS or x.ndim != 1: raise SystemExit("Kayit 16 kHz mono olmali (kaydet.py ciktisi).")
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
    n = int((len(x) / FS - PEN) / ADIM) + 1
    satirlar, say = [], {}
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
        say[etiket] = say.get(etiket, 0) + 1
        satirlar.append(dict(pencere=p, bas_sn=f"{wa:.2f}", bit_sn=f"{wb:.2f}", etiket=etiket, klip_no=no, kaynak=kaynak))
    cikti = kayit.with_name(kayit.stem + "_etiket.csv")
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0])); w.writeheader(); w.writerows(satirlar)
    print("Pencere etiketleri:", ", ".join(f"{k} {v}" for k, v in sorted(say.items())))
    print(f"-> {cikti}")
    print("KALITE: " + ("TAMAM" if not uyari else "DIKKAT\n  - " + "\n  - ".join(uyari)))

if __name__ == "__main__":
    main()
