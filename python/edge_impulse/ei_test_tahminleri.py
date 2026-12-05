"""Edge Impulse 'Classify all' test sonuclarini (pencere olasiliklari) CSV'ye indirir.

Kullanim (depo kokunde, .venv aktif):
    python python\\edge_impulse\\ei_test_tahminleri.py --proje 1176291 --impulse 1 --anahtar ..\\anahtarlar\\ei_anahtar_model2.txt --cikti ..\\Olcumler\\faz1_model\\test_tahminleri_model2.csv

Not: Studio'da Model testing -> Classify all daha once calistirilmis olmali.
Cikti sutunlari: dosya, etiket, kayit, sira, alarm, arka_plan, kapi_calma, kapi_zili
"""
import argparse, csv, json, urllib.request

SINIFLAR = ["alarm", "arka_plan", "kapi_calma", "kapi_zili"]

def sayfa(proje, impulse, anahtar, offset, limit=500):
    url = (f"https://studio.edgeimpulse.com/v1/api/{proje}/classify/all/result/page"
           f"?limit={limit}&offset={offset}&variant=float32&impulseId={impulse}")
    istek = urllib.request.Request(url, headers={"x-api-key": anahtar})
    with urllib.request.urlopen(istek, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--proje", required=True)
    p.add_argument("--impulse", required=True)
    p.add_argument("--anahtar", required=True)
    p.add_argument("--cikti", required=True)
    a = p.parse_args()
    anahtar = open(a.anahtar, encoding="utf-8").read().strip()

    satirlar, offset = [], 0
    while True:
        j = sayfa(a.proje, a.impulse, anahtar, offset)
        if not j.get("success"):
            raise SystemExit(f"API hatasi: {j.get('error')}")
        parca = j.get("result", [])
        if not parca:
            break
        for o in parca:
            ad = o["sample"]["filename"]              # ör. alarm.fs736926_736926.012
            etiket, kayit, sira = ad.split(".")
            sonuc = o["classifications"][0]["result"][0]
            satirlar.append([ad, etiket, kayit, int(sira)] + [sonuc.get(s, 0.0) for s in SINIFLAR])
        offset += len(parca)
        print(f"  {offset} ornek alindi")

    satirlar.sort(key=lambda s: (s[1], s[2], s[3]))
    with open(a.cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "etiket", "kayit", "sira"] + SINIFLAR)
        w.writerows(satirlar)
    print(f"Tamam: {len(satirlar)} satir -> {a.cikti}")

if __name__ == "__main__":
    main()
