"""arka_plan_secim.py'nin sectigi FSD50K kliplerini Freesound'dan indirir
(yuksek kaliteli on izleme, mp3).

Kullanim:  python arka_plan_indir.py
- Liste:   Veri/ham/FSD50K_arka_plan/secim.csv
- Cikti:   Veri/ham/FSD50K_arka_plan/<klasor>/<freesound_id>.mp3
           Veri/ham/FSD50K_arka_plan/indirilen.csv (sure, kullanici, lisans)
- API anahtari: C:/Projeler/Tasarim/anahtarlar/freesound_anahtar.txt (depo DISINDA)
- Yarida kalirsa tekrar calistir: inmis dosyalari atlar. Gunluk istek siniri
  dolarsa (HTTP 429) durur; ertesi gun tekrar calistirilir.
"""
import csv, json, sys, time, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
KLASOR = Y.HAM / "FSD50K_arka_plan"
ANAHTAR = Y.anahtar("freesound_anahtar.txt")

def api(url):
    istek = urllib.request.Request(url, headers={"Authorization": f"Token {ANAHTAR}"})
    with urllib.request.urlopen(istek, timeout=30) as r:
        return r.read()

def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows hata mesajlarindaki Turkce harfler
    with open(KLASOR / "secim.csv", encoding="utf-8") as f:
        secim = list(csv.DictReader(f))
    print("Secilen klip:", len(secim), flush=True)
    liste_yolu = KLASOR / "indirilen.csv"
    yeni = not liste_yolu.exists()
    liste = open(liste_yolu, "a", newline="", encoding="utf-8")
    yaz = csv.writer(liste)
    if yeni:
        yaz.writerow(["freesound_id", "klasor", "sure_sn", "kullanici", "lisans"])
    tamam = hata = atla = 0
    for i, s in enumerate(secim, 1):
        fid, klasor = s["freesound_id"], s["klasor"]
        hedef = KLASOR / klasor / f"{fid}.mp3"
        if hedef.exists():
            atla += 1
            continue
        hedef.parent.mkdir(parents=True, exist_ok=True)
        try:
            bilgi = json.loads(api(f"https://freesound.org/apiv2/sounds/{fid}/"
                                   "?fields=id,duration,username,license,previews"))
            veri = api(bilgi["previews"]["preview-hq-mp3"])
            hedef.write_bytes(veri)
            yaz.writerow([fid, klasor, bilgi["duration"], bilgi["username"], bilgi["license"]])
            liste.flush()
            tamam += 1
        except urllib.error.HTTPError as e:
            hata += 1
            print(f"  [{fid}] HTTP {e.code}", flush=True)
            if e.code == 429:
                print("Istek siniri doldu. Yarin tekrar calistir (inenler atlanir).", flush=True)
                break
            if e.code == 401:
                print("Anahtar gecersiz. freesound_anahtar.txt dosyasini kontrol et.", flush=True)
                break
        except Exception as e:
            hata += 1
            print(f"  [{fid}] hata: {e}", flush=True)
        if i % 25 == 0:
            print(f"{i}/{len(secim)}  indirilen={tamam} atlanan={atla} hata={hata}", flush=True)
        time.sleep(1.1)   # dakikada 60 istek sinirinin altinda kal
    liste.close()
    print(f"Bitti. indirilen={tamam} atlanan(zaten var)={atla} hata={hata}", flush=True)

if __name__ == "__main__":
    main()
