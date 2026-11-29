"""Karar katmani simulasyonu (Dokuman v2.9, Bolum 5 - sureye dayali yukseltme).

Girdi : Veri/test_tahminleri_model2.csv  (ei_test_tahminleri.py ciktisi; pencere olasiliklari)
Cikti : ekrana + Olcumler/karar_simulasyonu_<surum>.txt

Zaman izgarasi 0,5 sn (cihazin pencere adimi). Arka plan ve kapi calma parcalari 1 sn adimla
hazirlandigi icin her tahmin iki 0,5 sn dilime yayilir (yaklasim). Atilan sessiz parcalar
(sira numarasindaki bosluklar) "arka plan" sayilir (temkinli secim).

Kurallar (parametreler sesin dogasindan turetildi, test sonucuna gore ayarlanmadi):
  ton(i)      : p_alarm + p_zil >= ESIK
  algilama    : son N_ALGI dilimin en az K_ALGI'si ton  -> titresim + etiket (alarm/zil cogunlugu)
  kapi uyarisi: son N_ALGI dilimin en az K_ALGI'si p_kapi >= ESIK
  suruyor(i)  : son N_BLOK dilimin (4 sn) en az K_BLOK'u ton
  ALARM       : suruyor, son T_YUKSELT sn boyunca kesintisiz (4 sn'lik bloklarin tamami) saglandi
"""
import csv, math, os, sys, collections

SURUM = "v1"
ADIM = 0.5
ESIK = 0.5
N_ALGI, K_ALGI = 3, 2          # 1,5 sn icinde 2 pencere
N_BLOK, K_BLOK = 8, 4          # 4 sn (bir T3 cevrimi) icinde 4 pencere
T_YUKSELT = 8.0                # sn
SINIF_ADIM = {"alarm": 0.5, "kapi_zili": 0.5, "arka_plan": 1.0, "kapi_calma": 1.0}

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GIRDI = os.path.join(KOK, "Veri", "test_tahminleri_model2.csv")
CIKTI = os.path.join(KOK, "Olcumler", f"karar_simulasyonu_{SURUM}.txt")

def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; m = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)); b = 1 + z*z/n
    return (100*(p + z*z/(2*n) - m)/b, 100*(p + z*z/(2*n) + m)/b)

def kayitlari_oku():
    d = collections.defaultdict(dict)
    for r in csv.DictReader(open(GIRDI, encoding="utf-8")):
        d[(r["etiket"], r["kayit"])][int(r["sira"])] = {s: float(r[s]) for s in ("alarm", "arka_plan", "kapi_calma", "kapi_zili")}
    return d

def izgara(etiket, parcalar):
    """Kaydi 0,5 sn dilimlere cevir."""
    tekrar = int(SINIF_ADIM[etiket] / ADIM)
    bos = {"alarm": 0, "arka_plan": 1, "kapi_calma": 0, "kapi_zili": 0}
    dilim = []
    for i in range(max(parcalar) + 1):
        dilim += [parcalar.get(i, bos)] * tekrar
    return dilim

def simule(dilim):
    ton = [p["alarm"] + p["kapi_zili"] >= ESIK for p in dilim]
    kapi = [p["kapi_calma"] >= ESIK for p in dilim]
    sonuc = {"ton_uyari": None, "ilk_etiket": None, "kapi_uyari": None, "alarm_zamani": None}
    blok_ok = []
    for i in range(len(dilim)):
        son = range(max(0, i - N_ALGI + 1), i + 1)
        if sonuc["ton_uyari"] is None and sum(ton[j] for j in son) >= K_ALGI:
            sonuc["ton_uyari"] = (i + 1) * ADIM + 0.5          # pencere sonu ~ tepki ani (yaklasik)
            a = sum(dilim[j]["alarm"] for j in son); z = sum(dilim[j]["kapi_zili"] for j in son)
            sonuc["ilk_etiket"] = "ALARM" if a > z else "KAPI ZILI"
        if sonuc["kapi_uyari"] is None and sum(kapi[j] for j in son) >= K_ALGI:
            sonuc["kapi_uyari"] = (i + 1) * ADIM + 0.5
        blok = ton[max(0, i - N_BLOK + 1): i + 1]
        blok_ok.append(len(blok) == N_BLOK and sum(blok) >= K_BLOK)
        gerek = int((T_YUKSELT - N_BLOK * ADIM) / ADIM) + 1     # 4 sn blok + 4 sn daha
        if sonuc["alarm_zamani"] is None and i + 1 >= gerek and all(blok_ok[i - gerek + 1: i + 1]):
            sonuc["alarm_zamani"] = (i + 1) * ADIM + 0.5
    sonuc["sure"] = len(dilim) * ADIM + 0.5
    return sonuc

def main():
    d = kayitlari_oku()
    sat = []
    yaz = lambda s="": (print(s), sat.append(s))
    yaz(f"Karar katmani simulasyonu {SURUM} - temel model (SesTanima-Model2, impulse 1), test kumesi")
    yaz(f"ESIK={ESIK} algilama {K_ALGI}/{N_ALGI} dilim, suruyor {K_BLOK}/{N_BLOK} dilim, T_YUKSELT={T_YUKSELT} sn, adim {ADIM} sn")
    gruplar = collections.defaultdict(list)
    for (etiket, kayit), parcalar in sorted(d.items()):
        gruplar[etiket].append((kayit, simule(izgara(etiket, parcalar))))

    def oran(ad, k, n):
        lo, hi = wilson(k, n)
        yaz(f"  {ad:44s} {k:3d}/{n:<3d} = %{100*k/n:5.1f}   (Wilson %95: %{lo:.0f}-{hi:.0f})" if n else f"  {ad}: -")

    yaz("\n== ALARM ==")
    A = gruplar["alarm"]
    oran("uyari (titresim) verildi", sum(s["ton_uyari"] is not None for _, s in A), len(A))
    oran("ilk etiket ALARM", sum(s["ilk_etiket"] == "ALARM" for _, s in A), len(A))
    uzun = [(k, s) for k, s in A if s["sure"] >= T_YUKSELT]
    oran(f"ALARM gosterildi (>= {T_YUKSELT:.0f} sn kayitlar)", sum(s["alarm_zamani"] is not None for _, s in uzun), len(uzun))
    for k, s in A:
        yaz(f"    {k:28s} sure {s['sure']:5.1f}  uyari {s['ton_uyari']}  ilk etiket {s['ilk_etiket']}  ALARM {s['alarm_zamani']}")

    yaz("\n== KAPI ZILI ==")
    Z = gruplar["kapi_zili"]
    oran("uyari (titresim) verildi", sum(s["ton_uyari"] is not None for _, s in Z), len(Z))
    oran("ilk etiket KAPI ZILI", sum(s["ilk_etiket"] == "KAPI ZILI" for _, s in Z), len(Z))
    oran("YANLIS: ALARM'a yukseldi", sum(s["alarm_zamani"] is not None for _, s in Z), len(Z))
    for k, s in Z:
        if s["sure"] >= T_YUKSELT or s["alarm_zamani"] or s["ton_uyari"] is None:
            yaz(f"    {k:28s} sure {s['sure']:5.1f}  uyari {s['ton_uyari']}  ilk etiket {s['ilk_etiket']}  ALARM {s['alarm_zamani']}")

    yaz("\n== KAPI CALMA ==")
    K = gruplar["kapi_calma"]
    oran("kapi uyarisi verildi", sum(s["kapi_uyari"] is not None for _, s in K), len(K))
    oran("YANLIS: ton uyarisi (alarm/zil)", sum(s["ton_uyari"] is not None for _, s in K), len(K))
    oran("YANLIS: ALARM'a yukseldi", sum(s["alarm_zamani"] is not None for _, s in K), len(K))

    yaz("\n== ARKA PLAN (kayitlar <= 5 sn; ALARM yukseltmesi bu kumede olculemez) ==")
    B = gruplar["arka_plan"]
    oran("YANLIS: herhangi bir uyari", sum((s["ton_uyari"] or s["kapi_uyari"]) is not None for _, s in B), len(B))
    oran("YANLIS: ton uyarisi (alarm/zil)", sum(s["ton_uyari"] is not None for _, s in B), len(B))
    oran("YANLIS: kapi uyarisi", sum(s["kapi_uyari"] is not None for _, s in B), len(B))
    yaz(f"  toplam arka plan suresi ~{sum(s['sure'] for _, s in B)/60:.1f} dk")
    for k, s in B:
        if s["ton_uyari"] or s["kapi_uyari"]:
            yaz(f"    {k:28s} ton {s['ton_uyari']}  kapi {s['kapi_uyari']}")

    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    open(CIKTI, "w", encoding="utf-8").write("\n".join(sat) + "\n")
    print(f"\n-> {CIKTI}")

if __name__ == "__main__":
    main()
