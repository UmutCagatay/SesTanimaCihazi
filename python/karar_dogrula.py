"""esp/cihaz/karar.h (C) ile python/karar_simulasyonu.py'nin ayni sonucu verdigini dogrular.

Kullanim (once C test programi derlenir; gcc gerekir):
  gcc -O2 -o karar_test test/karar_test.c
  python python/karar_dogrula.py ./karar_test                 # Faz 1 test tahminleri: C <-> Python
  python python/karar_dogrula.py ./karar_test --log <log.txt>  # cihaz seri log'unu C kuralindan gecir

Test modunda her kayit icin ilk ton uyarisi zamani, ilk etiket, ilk kapi uyarisi ve ALARM zamani
iki uygulamada karsilastirilir; fark sayisi 0 olmali. Ayrica C'nin verdigi ozet sayilar yazilir.
"""
import os, re, subprocess, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import karar_simulasyonu as ks

TON_B, YUK, TON_S, KAPI_B, KAPI_S = 1, 2, 4, 8, 16
ETIKET = {1: "KAPI ZILI", 2: "ALARM"}

def c_calistir(ikili, kayitlar):
    """kayitlar: [(ad, [(alarm, zil, kapi), ...]), ...] -> {ad: [(no, olay, etiket), ...]}"""
    girdi = []
    for ad, pen in kayitlar:
        girdi.append(f"R {ad}")
        girdi += [f"P {a:.6f} {z:.6f} {k:.6f}" for a, z, k in pen]
    cikti = subprocess.run([ikili], input="\n".join(girdi) + "\n", capture_output=True, text=True, check=True).stdout
    olaylar = collections.defaultdict(list)
    for s in cikti.splitlines():
        p = s.split()
        if p[0] == "O": olaylar[p[1]].append((int(p[2]), int(p[3]), int(p[4])))
    return olaylar

def zaman(no):  # karar_simulasyonu ile ayni: sesin basindan (dolgu dusulur), pencere sonu
    return (no - ks.DOLGU + 1) * ks.ADIM + 0.5

def test_modu(ikili):
    d = ks.kayitlari_oku()
    kayitlar, py = [], {}
    for (etiket, kayit), parcalar in sorted(d.items()):
        dilim = ks.izgara(etiket, parcalar)
        ad = f"{etiket}/{kayit}"
        kayitlar.append((ad, [(p["alarm"], p["kapi_zili"], p["kapi_calma"]) for p in dilim]))
        py[ad] = (etiket, ks.simule(dilim))
    c = c_calistir(ikili, kayitlar)
    fark = 0
    ozet = collections.defaultdict(collections.Counter)
    for ad, (etiket, s) in py.items():
        ol = c.get(ad, [])
        ilk = lambda bit: next((x for x in ol if x[1] & bit), None)
        tb, kb, yk = ilk(TON_B), ilk(KAPI_B), ilk(YUK)
        cs = {"ton_uyari": zaman(tb[0]) if tb else None,
              "ilk_etiket": ETIKET[tb[2]] if tb else None,
              "kapi_uyari": zaman(kb[0]) if kb else None,
              "alarm_zamani": zaman(yk[0]) if yk else None}
        for anahtar, deger in cs.items():
            if s[anahtar] != deger:
                fark += 1
                print(f"FARK {ad} {anahtar}: python={s[anahtar]} c={deger}")
        o = ozet[etiket]; o["kayit"] += 1
        o["ton uyarisi"] += tb is not None; o["kapi uyarisi"] += kb is not None; o["ALARM"] += yk is not None
        o["ilk etiket ALARM"] += bool(tb and tb[2] == 2)
        o["herhangi uyari"] += (tb is not None) or (kb is not None)
    print(f"Kayit: {len(py)}  |  C <-> Python fark sayisi: {fark}")
    for etiket in ("alarm", "kapi_zili", "kapi_calma", "arka_plan"):
        print(f"  {etiket:11s} " + "  ".join(f"{k} {v}" for k, v in ozet[etiket].items()))

def log_modu(ikili, yol):
    satir_re = re.compile(r"#(\d+) \|.*?\| \*?alarm ([\d.]+) \*?arka_plan ([\d.]+) \*?kapi_calma ([\d.]+) \*?kapi_zili ([\d.]+)")
    bolum, pen, bolum_of = "baslangic", [], []
    for s in open(yol, encoding="utf-8"):
        m = re.match(r"\s*----- (.*) -----", s)
        if m: bolum = m.group(1); continue
        m = satir_re.search(s)
        if m:
            _, a, b, k, z = m.groups()
            pen.append((float(a), float(z), float(k))); bolum_of.append(bolum)
    ol = c_calistir(ikili, [("log", pen)]).get("log", [])
    sayac = collections.OrderedDict()
    for b in bolum_of: sayac.setdefault(b, collections.Counter())
    for no, o, et in ol:
        b = bolum_of[no]
        if o & TON_B: sayac[b][f"TON ({ETIKET[et]})"] += 1
        if o & YUK:   sayac[b]["ALARM!"] += 1
        if o & KAPI_B: sayac[b]["KAPI"] += 1
        bits = [n for bit, n in ((TON_B, "TON basladi"), (YUK, "ALARM!"), (TON_S, "TON bitti"), (KAPI_B, "KAPI basladi"), (KAPI_S, "KAPI bitti")) if o & bit]
        print(f"  #{no + 1:<4d} {b[:30]:30s} {', '.join(bits)}" + (f" [{ETIKET[et]}]" if o & TON_B else ""))
    print(f"Pencere: {len(pen)} (~{len(pen) * ks.ADIM / 60:.1f} dk)")
    for b, c in sayac.items():
        print(f"  {b[:42]:42s} " + (", ".join(f"{k} {v}" for k, v in c.items()) or "-"))

if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[2] == "--log": log_modu(sys.argv[1], sys.argv[3])
    else: test_modu(sys.argv[1])
