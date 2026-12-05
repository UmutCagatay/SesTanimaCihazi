"""FSD50K'dan secilen klipleri Freesound'dan (yuksek kaliteli on izleme, mp3) indirir.

Kullanim:  python freesound_indir.py
- API anahtari: C:\\Projeler\\Tasarim\\anahtarlar\\freesound_anahtar.txt (tek satir, depo DISINDA)
- Cikti:      C:\\Projeler\\Tasarim\\Veri\\ham\\FSD50K_secim\\<sinif>\\<freesound_id>.mp3
- Liste:      C:\\Projeler\\Tasarim\\Veri\\ham\\FSD50K_secim\\liste.csv
- Yarida kalirsa tekrar calistir: inmis dosyalari atlar.
"""
import csv, json, sys, time, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
FSD = Y.HAM / "FSD50K"
CIKTI = Y.HAM / "FSD50K_secim"
ANAHTAR = Y.anahtar("freesound_anahtar.txt")

# sinif klasoru -> FSD50K etiketleri (ana etiketler + collection)
SECIM = {
    "kapi_zili":  {"Doorbell", "Ding-dong"},
    "kapi_calma": {"Knock"},
    "siren":      {"Siren", "Ambulance_(siren)", "Police_car_(siren)",
                   "Fire_engine_and_fire_truck_(siren)", "Civil_defense_siren"},
    "alarm":      {"Fire_alarm"},
}

# Etiket temizliginde cikarilan klipler (27 Kasim 2026; dosyalari silindi) -> tekrar indirilmez
CIKARILAN = {
    # alarm: can, siren tipi, anons, efekt, okul zili
    "128021", "165542", "210513", "22457", "25032", "270643", "316843", "323238", "393524",
    "64073", "66973", "82797",
    # kapi_zili: bisiklet zili, metro/asansor/saat/buzdolabi, dukkan kapisi zili, kopya (remix),
    # kopek baskin, kirli/kotu kayitlar
    "131989", "342654", "400695", "187306", "100634", "253982", "243607", "277510", "403213",
    "426594", "196368", "196370", "196371", "196372", "196373", "196374", "196375", "196376",
    "196377", "196378", "196379", "196380", "192761", "399092", "348322", "171755", "20285",
    "77892", "332858", "31775", "88243", "418074", "110165",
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
                if etiketler & hedef and satir["fname"] not in secim and satir["fname"] not in CIKARILAN:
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
