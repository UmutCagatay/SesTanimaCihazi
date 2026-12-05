"""Cihaz kaydi olcumu: model + karar kurali, pencere ve olay bazinda (Faz 3, Dokuman v2.16).

Kullanim (Claude'un Linux ortaminda; PC calistirici ve karar_test orada derli):
    python olc.py <kayit.wav> [<kayit2.wav> ...] [--calistirici YOL] [--karar YOL] [--hpf HZ (varsayilan: kartla ayni)] [--rapor KLASOR]
Girdi:  her kaydin yaninda etiketle.py ciktilari: <kayit>_etiket.csv + <kayit>_olaylar.csv
Cikti:  ekrana + <rapor>/<kayit>_olcum.txt, <kayit>_olaylar_sonuc.csv, <kayit>_pc.txt (calistirici log'u)
        (varsayilan rapor klasoru: C:\\Projeler\\Tasarim\\Olcumler\\faz3_cihaz)

Ne olcer:
 1. PENCERE bazinda: etiketli her pencerede modelin en yuksek sinifi (karisiklik tablosu). belirsiz / isaret /
    disari pencereleri sayilmaz. Telefondan calinan arka plan klibi pencereleri ayri satir: "arka_plan(tel)".
 2. OLAY bazinda (karar kurali = esp/cihaz/karar.h, kartla birebir; karar_test ile):
    - Pencere w'nin karari pencerenin SONUNDA verilir: t = w * 0,5 + 1 sn.
    - Hedef klip / vurus grubu [bas, bit]: bekleme araligi [bas, bit + BITIS_PAYI]. Alarm/zil -> TON uyarisi,
      kapi -> KAPI uyarisi bu aralikta BASLADIYSA "uyari". Baslamadiysa ama ayni turden bir uyari klip basladiginda
      zaten suruyorsa "suruyordu" (onceki sesten kalan; kacirildi sayilmaz, ayri). Yoksa "kacirildi".
      Ek: etiket (ALARM / KAPI ZILI), alarmda "ALARM!" (yalniz sesi >= 8 sn olan kliplerde) ve sesin
      basindan suresi, zilde "ALARM!'a yukseldi mi", kapi/zil klibinde yanlis turden uyari.
    - Telefondan arka plan klibi: aralikta herhangi bir uyari baslarsa -> yanlis uyari (klip bazinda).
    - Serbest yanlis uyari: hicbir olay araliginda olmayan, isaretin [bas - 1, bit + 2] sn'si disinda baslayan
      uyarilar / bu araliklar cikarilmis olcum suresi (dakika). Olcum araliginin ilk KARAR_GECIKME (2) sn'si
      hem sayimdan hem sureden cikar (o anda baslayan uyarinin sesi aralik oncesinden olabilir).
    - Oranlar Wilson %95 araligiyla, KLIP sayisiyla (ayni klibin turlari ayri raporlanir).
"""
import csv, math, os, re, statistics, subprocess, sys
from pathlib import Path

ADIM, PEN = 0.5, 1.0
BITIS_PAYI = 4.0          # bitis kurali uyariyi ses bittikten sonra ~4 sn uzatabilir (Dokuman Bolum 5)
ISARET_ONCE, ISARET_SONRA = 1.0, 2.0
KARAR_GECIKME = 2.0       # uyari, sesin basindan ~1-1,5 sn sonra baslar (2/3 pencere, karar pencere sonunda):
                          # olcum araliginin ilk 2 sn'sinde baslayan uyarinin sesi aralik oncesinden olabilir -> sayilmaz, sureden de dusulur
ALARM_EN_AZ = 8.0         # ALARM! olcusu yalniz sesi bu kadar suren kliplerde (T_yukselt)
SINIFLAR = ["alarm", "arka_plan", "kapi_calma", "kapi_zili"]
HEDEF = {"alarm": "TON", "kapi_zili": "TON", "kapi_calma": "KAPI"}
EV = Path.home()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
VARSAYILAN_RAPOR = Y.OLCUMLER / "faz3_cihaz"

def wilson(k, n, z=1.96):
    if n == 0: return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, m - h), min(1, m + h)

def oran(k, n):
    a, b = wilson(k, n)
    return f"{k}/{n}" + (f" (%{100 * a:.0f}-{100 * b:.0f})" if n else "")

def model_calistir(wav, calistirici, hpf):
    """PC calistirici -> pencere no (0'dan) -> {sinif: olasilik}; log metni."""
    komut = [calistirici, str(wav)] + (["--hpf", str(hpf)] if hpf != "" else [])
    cikti = subprocess.run(komut, capture_output=True, text=True, check=True).stdout
    p = {}
    for satir in cikti.splitlines():
        m = re.match(r"#(\d+) \|", satir)
        if not m: continue
        v = {ad.lstrip("*"): float(d) for ad, d in re.findall(r"(\*?[a-z_]+) (-?[\d.]+)", satir.split("ms |", 1)[1])}
        p[int(m.group(1)) - 1] = v
    return p, cikti

def karar_calistir(p, karar):
    """karar_test (karar.h) -> uyari listesi: dict(tur, bas_w, bit_w, etiket, alarm_w)."""
    girdi = "R kayit\n" + "".join(f"P {p[w]['alarm']} {p[w]['kapi_zili']} {p[w]['kapi_calma']}\n" for w in sorted(p))
    cikti = subprocess.run([karar], input=girdi, capture_output=True, text=True, check=True).stdout
    uyari, ton, kapi = [], None, None
    for satir in cikti.splitlines():
        if not satir.startswith("O "): continue
        _, _, w, bit, et = satir.split(); w, bit, et = int(w), int(bit), int(et)
        if bit & 4 and ton: ton["bit_w"] = w; ton = None
        if bit & 16 and kapi: kapi["bit_w"] = w; kapi = None
        if bit & 1:
            ton = dict(tur="TON", bas_w=w, bit_w=None, etiket="ALARM" if et == 2 else "KAPI ZILI", alarm_w=None); uyari.append(ton)
        if bit & 2 and ton: ton["alarm_w"] = w
        if bit & 8:
            kapi = dict(tur="KAPI", bas_w=w, bit_w=None, etiket="KAPI", alarm_w=None); uyari.append(kapi)
    return uyari

t_w = lambda w: w * ADIM + PEN      # pencere w'nin karar ani (pencerenin sonu)

def olc(wav, calistirici, karar, hpf, rapor):
    et_csv, ol_csv = wav.with_name(wav.stem + "_etiket.csv"), wav.with_name(wav.stem + "_olaylar.csv")
    if not (et_csv.exists() and ol_csv.exists()):
        raise SystemExit(f"{wav.name}: once etiketle.py calistirilmali ({et_csv.name}, {ol_csv.name} yok).")
    etiket = list(csv.DictReader(open(et_csv, encoding="utf-8")))
    olay = list(csv.DictReader(open(ol_csv, encoding="utf-8")))
    for o in olay:
        o["bas"], o["bit"] = float(o["bas_sn"]), float(o["bit_sn"])
        o["ilk"] = float(o["ilk_ses_sn"]) if o["ilk_ses_sn"] else o["bas"]
    kapsam = next(o for o in olay if o["sinif"] == "kapsam")
    isaret = [o for o in olay if o["sinif"] == "isaret"]
    klipler = [o for o in olay if o["sinif"] in HEDEF or o["sinif"] == "arka_plan"]
    p, log = model_calistir(wav, calistirici, hpf)
    uyari = karar_calistir(p, karar)
    son_w = max(p)
    for u in uyari:
        u["bas"] = t_w(u["bas_w"]); u["bit"] = t_w(u["bit_w"] if u["bit_w"] is not None else son_w)
        u["alarm"] = t_w(u["alarm_w"]) if u["alarm_w"] is not None else None
    sat = []
    yaz = lambda s="": sat.append(s)
    hz = re.search(r"hpf (\d+) Hz", log); hz = hz.group(1) if hz else "?"
    yaz(f"=== {wav.name} | model: PC calistirici (kartla ayni int8), suzgec {hz} Hz | karar: karar.h ===")
    yaz(f"Olcum kapsami: {kapsam['bas']:.1f}-{kapsam['bit']:.1f} sn ({(kapsam['bit'] - kapsam['bas']) / 60:.1f} dk) | pencere {len(p)} | uyari {len(uyari)}")

    # --- 1. pencere bazinda ---
    tel_arka = {o["no"] for o in klipler if o["sinif"] == "arka_plan"}
    kar = {}
    for r in etiket:
        e = r["etiket"]
        if e not in SINIFLAR: continue
        if e == "arka_plan" and r["klip_no"] in tel_arka: e = "arka_plan(tel)"
        w = int(r["pencere"])
        if w not in p: continue
        tah = max(SINIFLAR, key=lambda s: p[w][s])
        kar.setdefault(e, {}).setdefault(tah, 0); kar[e][tah] += 1
    yaz("\n1) PENCERE BAZINDA (satir = gercek etiket, sutun = modelin en yuksek sinifi)")
    yaz(f"{'':16s}" + "".join(f"{s:>11s}" for s in SINIFLAR) + f"{'dogru':>14s}")
    for e in ["alarm", "kapi_zili", "kapi_calma", "arka_plan", "arka_plan(tel)"]:
        if e not in kar: continue
        n = sum(kar[e].values()); d = kar[e].get(e.split("(")[0], 0)
        yaz(f"{e:16s}" + "".join(f"{kar[e].get(s, 0):11d}" for s in SINIFLAR) + f"{100 * d / n:12.1f} %")

    # --- 2. olay bazinda ---
    sonuc = []
    for o in klipler:
        a, b = o["bas"], o["bit"] + BITIS_PAYI
        r = dict(no=o["no"], sinif=o["sinif"], kaynak=o["kaynak"], bas_sn=f"{o['bas']:.2f}", ses_sn=f"{o['bit'] - o['ilk']:.1f}",
                 sonuc="", gecikme_sn="", etiket="", alarm_sn="", yanlis_tur="")
        icinde = [u for u in uyari if a <= u["bas"] <= b]
        if o["sinif"] == "arka_plan":
            r["sonuc"] = "yanlis_uyari" if icinde else "temiz"
            r["yanlis_tur"] = " ".join(u["etiket"] for u in icinde)
        else:
            tur = HEDEF[o["sinif"]]
            u = next((u for u in icinde if u["tur"] == tur), None)
            suruyor = next((v for v in uyari if v["tur"] == tur and v["bas"] < a <= v["bit"]), None)
            if u:
                r["sonuc"] = "uyari"; r["gecikme_sn"] = f"{u['bas'] - o['ilk']:.1f}"; r["etiket"] = u["etiket"]
                if tur == "TON" and u["alarm"] is not None and u["alarm"] <= b:
                    r["alarm_sn"] = f"{u['alarm'] - o['ilk']:.1f}"
            elif suruyor:
                r["sonuc"] = "suruyordu"; r["etiket"] = suruyor["etiket"]
            else:
                r["sonuc"] = "kacirildi"
            r["yanlis_tur"] = " ".join(v["etiket"] for v in icinde if v["tur"] != tur)
        sonuc.append(r)

    yaz(f"\n2) OLAY BAZINDA (uyari = klibin basi ile bitisi + {BITIS_PAYI:g} sn arasinda baslayan uyari; Wilson %95)")
    for s in ["alarm", "kapi_zili", "kapi_calma"]:
        l = [r for r in sonuc if r["sinif"] == s]
        if not l: continue
        n = len(l); u = [r for r in l if r["sonuc"] == "uyari"]
        sr = sum(r["sonuc"] == "suruyordu" for r in l); kc = sum(r["sonuc"] == "kacirildi" for r in l)
        gec = sorted(float(r["gecikme_sn"]) for r in u)
        yaz(f"- {s}: uyari {oran(len(u), n)} | suruyordu {sr} | kacirildi {kc}"
            + (f" | gecikme medyan {statistics.median(gec):.1f} sn (en cok {gec[-1]:.1f})" if gec else ""))
        if s == "alarm":
            dog = sum(r["etiket"] == "ALARM" for r in u)
            uzun = [r for r in l if float(r["ses_sn"]) >= ALARM_EN_AZ]
            ya = [float(r["alarm_sn"]) for r in uzun if r["alarm_sn"]]
            yaz(f"    ilk etiket ALARM {oran(dog, len(u))} | ALARM! (sesi >= {ALARM_EN_AZ:g} sn) {oran(len(ya), len(uzun))}"
                + (f", sesin basindan {min(ya):.1f}-{max(ya):.1f} sn" if ya else ""))
        if s == "kapi_zili":
            dog = sum(r["etiket"] == "KAPI ZILI" for r in u); yuk = sum(bool(r["alarm_sn"]) for r in l)
            yaz(f"    dogru etiket (KAPI ZILI) {oran(dog, len(u))} | ALARM!'a yukseldi {yuk}/{n} (bilinen sinirlama: uzun zil)")
        yt = sum(bool(r["yanlis_tur"]) for r in l)
        if yt: yaz(f"    ayrica yanlis turden uyari: {yt} klipte")
    l = [r for r in sonuc if r["sinif"] == "arka_plan"]
    if l:
        k = sum(r["sonuc"] == "yanlis_uyari" for r in l)
        yaz(f"- arka plan (telefondan): yanlis uyari {oran(k, len(l))} klipte")

    # serbest yanlis uyari
    disla = [(o["bas"], o["bit"] + BITIS_PAYI) for o in klipler] + [(o["bas"] - ISARET_ONCE, o["bit"] + ISARET_SONRA) for o in isaret]
    disla.sort(); birlesik = []
    k0 = kapsam["bas"] + KARAR_GECIKME
    for a, b in disla:
        a, b = max(a, k0), min(b, kapsam["bit"])
        if b <= a: continue
        if birlesik and a <= birlesik[-1][1]: birlesik[-1][1] = max(birlesik[-1][1], b)
        else: birlesik.append([a, b])
    sure = (kapsam["bit"] - k0) - sum(b - a for a, b in birlesik)
    serbest = [u for u in uyari if k0 <= u["bas"] <= kapsam["bit"] and not any(a <= u["bas"] <= b for a, b in birlesik)]
    yaz(f"- serbest yanlis uyari (olay/isaret araliklari disinda): {len(serbest)} uyari / {sure / 60:.2f} dk"
        + (f" = {len(serbest) / (sure / 60):.2f} / dk" if sure > 0 else ""))
    for u in serbest:
        yaz(f"    {u['bas']:7.1f} sn  {u['etiket']}" + ("  -> ALARM!" if u["alarm"] else "") + f"  ({u['bit'] - u['bas']:.1f} sn surdu)")

    yaz("\n3) KLIP KLIP")
    yaz(f"{'no':>3s} {'sinif':10s} {'kaynak':18s} {'ses_sn':>6s} {'sonuc':12s} {'gecikme':>7s} {'etiket':10s} {'ALARM!':>6s} yanlis_tur")
    for r in sonuc:
        yaz(f"{r['no']:>3s} {r['sinif']:10s} {r['kaynak'][:18]:18s} {r['ses_sn']:>6s} {r['sonuc']:12s} {r['gecikme_sn']:>7s} {r['etiket']:10s} {r['alarm_sn']:>6s} {r['yanlis_tur']}")

    metin = "\n".join(sat)
    print(metin)
    rapor.mkdir(parents=True, exist_ok=True)
    (rapor / f"{wav.stem}_olcum.txt").write_text(metin + "\n", encoding="utf-8")
    (rapor / f"{wav.stem}_pc.txt").write_text(log, encoding="utf-8")
    if sonuc:
        with open(rapor / f"{wav.stem}_olaylar_sonuc.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(sonuc[0])); w.writeheader(); w.writerows(sonuc)
    return sonuc

def main():
    a = sys.argv[1:]
    def secenek(ad, v):
        if ad in a:
            i = a.index(ad); v = a[i + 1]; del a[i:i + 2]
        return v
    calistirici = secenek("--calistirici", os.environ.get("EI_CALISTIRICI", str(EV / "derle/pc/ei_calistir")))
    karar = secenek("--karar", os.environ.get("KARAR_TEST", str(EV / "karar_test")))
    hpf = secenek("--hpf", "")              # bos = calistiricinin varsayilani (hpf.h HPF_HZ, kartla ayni)
    rapor = Path(secenek("--rapor", str(VARSAYILAN_RAPOR)))
    if not a: raise SystemExit(__doc__)
    turlar = [(Path(w).stem, olc(Path(w), calistirici, karar, hpf, rapor)) for w in a]
    if len(turlar) > 1:                                      # ayni klipler birden cok turda: yan yana
        print("\n=== TURLAR YAN YANA (ayni klip) ===")
        anahtar = lambda r: (r["sinif"], r["kaynak"], r["ses_sn"])
        tum = {}
        for i, (_, l) in enumerate(turlar):
            for r in l: tum.setdefault(anahtar(r), [""] * len(turlar))[i] = r["sonuc"] + (f"/{r['etiket']}" if r["etiket"] else "")
        print(f"{'sinif':10s} {'kaynak':18s} " + " ".join(f"{ad[:22]:22s}" for ad, _ in turlar))
        for (s, k, _), v in sorted(tum.items()):
            print(f"{s:10s} {k[:18]:18s} " + " ".join(f"{x:22s}" for x in v))

if __name__ == "__main__":
    main()
