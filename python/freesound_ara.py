"""Freesound'da gercek duman/yangin alarmi kayitlarini arar ve indirir (yuksek kaliteli mp3 on izleme).

Kullanim:  python freesound_ara.py            -> once sadece arar, ne bulacagini listeler
           python freesound_ara.py indir      -> bulunanlari indirir
- API anahtari: C:\\Projeler\\Tasarim\\freesound_anahtar.txt
- Cikti: C:\\Projeler\\Tasarim\\Veri\\freesound_alarm\\<id>.mp3  + liste.csv
- FSD50K_secim'de zaten olan kayitlar atlanir (ayni kaydi iki kez almayalim).
"""
import csv, json, sys, time, urllib.parse, urllib.request
from pathlib import Path

TASARIM = Path(__file__).resolve().parents[2]
CIKTI = TASARIM / "Veri" / "freesound_alarm"
ANAHTAR = (TASARIM / "freesound_anahtar.txt").read_text(encoding="utf-8").strip()

ARAMALAR = ["smoke alarm", "smoke detector", "fire alarm beep", "smoke alarm beeping"]
SURE = "[1 TO 60]"                       # 1-60 sn arasi kayitlar
DISLA = ["clock", "car alarm", "car-alarm", "phone", "watch", "game", "synth", "music", "siren",
         "explosion", "grenade", "debris", "breaking", "break", "smash"]

# Isimden elle elenenler (26 Kasim 2026): pil zayif "cirp" sesi, konusmali PSA, mutfak saati,
# dis fircasi, sanatsal/belirsiz efektler -> duman alarmi degil.
DISLA_ID = {819807, 819808, 649168, 802099, 843299, 692501, 509721, 154956, 154954, 460310, 222628}

def api(url):
    r = urllib.request.Request(url, headers={"Authorization": f"Token {ANAHTAR}"})
    with urllib.request.urlopen(r, timeout=30) as y:
        return y.read()

def ara():
    mevcut = {p.stem for p in (TASARIM / "Veri" / "FSD50K_secim").glob("*/*.mp3")}
    bulunan = {}
    for q in ARAMALAR:
        url = ("https://freesound.org/apiv2/search/text/?"
               + urllib.parse.urlencode({"query": q, "filter": f"duration:{SURE}",
                                         "fields": "id,name,duration,username,license,tags,previews",
                                         "page_size": 150}))
        sonuc = json.loads(api(url))
        print(f"'{q}': {sonuc['count']} sonuc")
        for s in sonuc["results"]:
            metin = (s["name"] + " " + " ".join(s["tags"])).lower()
            if s["id"] in DISLA_ID or str(s["id"]) in mevcut or any(d in metin for d in DISLA):
                continue
            bulunan[s["id"]] = s
        time.sleep(1.1)
    return bulunan

def main():
    bulunan = ara()
    toplam = sum(s["duration"] for s in bulunan.values())
    print(f"\nSecilen: {len(bulunan)} kayit, toplam {toplam/60:.1f} dk")
    for s in bulunan.values():
        print(f"  {s['id']:>7}  {s['duration']:5.1f} sn  {s['name'][:60]}")
    if len(sys.argv) < 2 or sys.argv[1] != "indir":
        print("\nIndirmek icin:  python freesound_ara.py indir")
        return
    CIKTI.mkdir(parents=True, exist_ok=True)
    with open(CIKTI / "liste.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["freesound_id", "ad", "sure_sn", "kullanici", "lisans"])
        for i, s in enumerate(bulunan.values(), 1):
            hedef = CIKTI / f"{s['id']}.mp3"
            if not hedef.exists():
                try:
                    hedef.write_bytes(api(s["previews"]["preview-hq-mp3"]))
                    time.sleep(1.1)
                except Exception as e:
                    print(f"  [{s['id']}] hata: {e}")
                    continue
            w.writerow([s["id"], s["name"], s["duration"], s["username"], s["license"]])
            if i % 25 == 0:
                print(f"{i}/{len(bulunan)}")
    print("Bitti ->", CIKTI)

if __name__ == "__main__":
    main()
