"""FSD50K'dan secilen klipleri Freesound'dan (yuksek kaliteli on izleme, mp3) indirir.

Kullanim:  python freesound_indir.py
- API anahtari: C:\\Projeler\\Tasarim\\freesound_anahtar.txt (tek satir, depo DISINDA)
- Cikti:      C:\\Projeler\\Tasarim\\Veri\\FSD50K_secim\\<sinif>\\<freesound_id>.mp3
- Liste:      C:\\Projeler\\Tasarim\\Veri\\FSD50K_secim\\liste.csv
- Yarida kalirsa tekrar calistir: inmis dosyalari atlar.
"""
import csv, json, time, urllib.request, urllib.error
from pathlib import Path

TASARIM = Path(__file__).resolve().parents[2]          # C:\Projeler\Tasarim
FSD = TASARIM / "Veri" / "FSD50K"
CIKTI = TASARIM / "Veri" / "FSD50K_secim"
ANAHTAR = (TASARIM / "freesound_anahtar.txt").read_text(encoding="utf-8").strip()

# sinif klasoru -> FSD50K etiketleri (ana etiketler + collection)
SECIM = {
    "kapi_zili":  {"Doorbell", "Ding-dong"},
    "kapi_calma": {"Knock"},
    "siren":      {"Siren", "Ambulance_(siren)", "Police_car_(siren)",
                   "Fire_engine_and_fire_truck_(siren)", "Civil_defense_siren"},
    "alarm":      {"Fire_alarm"},
}

def secilenleri_bul():
    dosyalar = [FSD / "FSD50K.ground_truth" / "dev.csv",
                FSD / "FSD50K.ground_truth" / "eval.csv",
                FSD / "FSD50K.metadata" / "collection" / "collection_dev.csv",
                FSD / "FSD50K.metadata" / "collection" / "collection_eval.csv"]
    secim = {}
    for d in dosyalar:
        for satir in csv.DictReader(open(d, encoding="utf-8")):
            etiketler = set(satir["labels"].split(","))
            for sinif, hedef in SECIM.items():
                if etiketler & hedef and satir["fname"] not in secim:
                    secim[satir["fname"]] = (sinif, satir["labels"])
    return secim

def api(url):
    istek = urllib.request.Request(url, headers={"Authorization": f"Token {ANAHTAR}"})
    with urllib.request.urlopen(istek, timeout=30) as r:
        return r.read()

def main():
    secim = secilenleri_bul()
    print("Secilen klip:", len(secim))
    for s in SECIM:
        print(f"  {s}: {sum(1 for v in secim.values() if v[0] == s)}")
    liste_yolu = CIKTI / "liste.csv"
    CIKTI.mkdir(parents=True, exist_ok=True)
    yeni = not liste_yolu.exists()
    liste = open(liste_yolu, "a", newline="", encoding="utf-8")
    yaz = csv.writer(liste)
    if yeni:
        yaz.writerow(["freesound_id", "sinif", "fsd50k_etiketler", "sure_sn", "kullanici", "lisans"])
    tamam = hata = atla = 0
    for i, (fid, (sinif, etiketler)) in enumerate(secim.items(), 1):
        hedef = CIKTI / sinif / f"{fid}.mp3"
        if hedef.exists():
            atla += 1
            continue
        hedef.parent.mkdir(parents=True, exist_ok=True)
        try:
            bilgi = json.loads(api(f"https://freesound.org/apiv2/sounds/{fid}/"
                                   "?fields=id,duration,username,license,previews"))
            veri = api(bilgi["previews"]["preview-hq-mp3"])
            hedef.write_bytes(veri)
            yaz.writerow([fid, sinif, etiketler, bilgi["duration"], bilgi["username"], bilgi["license"]])
            liste.flush()
            tamam += 1
        except urllib.error.HTTPError as e:
            hata += 1
            print(f"  [{fid}] HTTP {e.code}")
            if e.code == 429:
                print("Istek siniri doldu. Yarin tekrar calistir (inenler atlanir).")
                break
            if e.code == 401:
                print("Anahtar gecersiz. freesound_anahtar.txt dosyasini kontrol et.")
                break
        except Exception as e:
            hata += 1
            print(f"  [{fid}] hata: {e}")
        if i % 25 == 0:
            print(f"{i}/{len(secim)}  indirilen={tamam} atlanan={atla} hata={hata}")
        time.sleep(1.1)   # dakikada 60 istek sinirinin altinda kal
    liste.close()
    print(f"Bitti. indirilen={tamam} atlanan(zaten var)={atla} hata={hata}")

if __name__ == "__main__":
    main()
