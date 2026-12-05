"""Freesound'da gercek duman/yangin alarmi kayitlarini arar ve indirir (yuksek kaliteli mp3 on izleme).

Kullanim:  python freesound_ara.py            -> sadece arar; adaylari Veri\\ham\\freesound_alarm\\adaylar.csv'ye yazar
           python freesound_ara.py indir      -> bulunanlari indirir (once adaylar gozden gecirilir,
                                                 istenmeyenler DISLA_ID'ye eklenir)
- Sinif tanimi (PROJE_DOKUMANI v2.2): normal dedektor alarmlarinin elektronik bip/tonlari
  (duman, gaz, CO). Can, siren, anons, efekt, pil-zayif "cik" sesi HARIC.
- API anahtari: C:\\Projeler\\Tasarim\\anahtarlar\\freesound_anahtar.txt
- Cikti: C:\\Projeler\\Tasarim\\Veri\\ham\\freesound_alarm\\<id>.mp3  + liste.csv
- FSD50K_secim'de zaten olan kayitlar atlanir (ayni kaydi iki kez almayalim).
"""
import csv, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
CIKTI = Y.HAM / "freesound_alarm"
ANAHTAR = Y.anahtar("freesound_anahtar.txt")

# v2 (27 Kasim 2026): dedektor turleri + farkli diller (cesitlilik icin)
ARAMALAR = ["smoke alarm", "smoke detector", "fire alarm beep", "smoke alarm beeping",
            "smoke alarm test", "CO alarm", "carbon monoxide alarm", "gas detector",
            "gas leak alarm", "heat detector", "fire alarm", "alarm beeping",
            "rauchmelder", "detecteur de fumee", "rookmelder", "detector de humo",
            "rilevatore fumo", "duman dedektoru"]
SURE = "[1 TO 60]"                       # 1-60 sn arasi kayitlar
# v3 (27 Kasim 2026): ZORUNLU kelime + az sayida kesin dislama. Kelimeyle "siren/chirp/bell"
# elemek gercek dedektor kayitlarini da atiyordu (etiketlerine bu kelimeler yazilmis) -> onlar
# insan gozuyle elenir. Tam kelime eslesmesi; '*' ile biten = kok.
GEREKLI = ["smoke*", "detector*", "fire alarm*", "fire-alarm*", "firealarm*", "co alarm*",
           "carbon monoxide", "carbon-monoxide", "rauchmelder*", "rookmelder*"]
DISLA = ["game*", "sci-fi", "scifi", "synth*", "car alarm*", "car-alarm*", "break*", "breaking",
         "explosion*", "fiction*", "phone*", "clock*", "watch", "timer*", "music*", "metal-detector",
         "metal detector*", "space"]

def eslesir(kelimeler, metin):
    for k in kelimeler:
        kalip = r"\b" + re.escape(k.rstrip("*")) + ("" if k.endswith("*") else r"\b")
        if re.search(kalip, metin):
            return k
    return None

def disla_mi(metin):
    if not eslesir(GEREKLI, metin):
        return "dedektor kelimesi yok"
    return eslesir(DISLA, metin)

# Isimden elle elenenler (26 Kasim 2026): pil zayif "cirp" sesi, konusmali PSA, mutfak saati,
# dis fircasi, sanatsal/belirsiz efektler -> duman alarmi degil.
DISLA_ID = {819807, 819808, 649168, 802099, 843299, 692501, 509721, 154956, 154954, 460310, 222628}
# FSD50K alarm etiket temizliginde cikarilanlar (27 Kasim 2026, dosyalari silindi)
DISLA_ID |= {128021, 165542, 210513, 22457, 25032, 270643, 316843, 323238, 393524, 64073, 66973, 82797}
# v3 aramasinda kullanici incelemesi (27 Kasim 2026): dinlenip/basliktan elenenler
DISLA_ID |= {780508,                                   # neredeyse sadece gurultu, alarm duyulmuyor
             733330, 733331, 733332,                   # Roblox icin kayit (oyun sesi)
             388709,                                   # kalitesiz kayit
             467435, 678345, 563455, 563456,           # can / cizgi film zili
             255180, 255181, 204960, 588728, 613651, 725952,   # siren tipi / itfaiye araci
             623746, 338355,                           # anons / kalabalik
             336892, 336895, 336896, 336898, 136634, 383254, 531855,   # efekt / oyun
             703573, 830310, 783829,                   # okul / coklu alarm
             554776, 851902}                           # belirsiz / zayif
DISLA_ID |= {824778,                                   # duman dedektoru pil-zayif otmesi, alarm degil
             168586}                                   # sadece anons
DISLA_ID |= {40713, 44029}                             # kullanici dinledi: sorunlu

def api(url):
    r = urllib.request.Request(url, headers={"Authorization": f"Token {ANAHTAR}"})
    with urllib.request.urlopen(r, timeout=30) as y:
        return y.read()

def ara():
    mevcut = {p.stem for p in (Y.HAM / "FSD50K_secim").glob("*/*.mp3")}
    eski = {p.stem for p in CIKTI.glob("*.mp3")}          # onceki aramadan inenler
    bulunan, elenen = {}, {}
    for q in ARAMALAR:
        url = ("https://freesound.org/apiv2/search/text/?"
               + urllib.parse.urlencode({"query": q, "filter": f"duration:{SURE}",
                                         "fields": "id,name,duration,username,license,tags,previews",
                                         "page_size": 150}))
        sonuc = json.loads(api(url))
        print(f"'{q}': {sonuc['count']} sonuc")
        for s in sonuc["results"]:
            metin = (s["name"] + " " + " ".join(s["tags"])).lower()
            if s["id"] in DISLA_ID or str(s["id"]) in mevcut or s["id"] in bulunan:
                continue
            neden = disla_mi(metin)
            if neden:
                elenen[s["id"]] = (neden, q, s)
                continue
            s["yeni"] = str(s["id"]) not in eski
            s["sorgu"] = q
            bulunan[s["id"]] = s
        time.sleep(1.1)
    print(f"Kelimeyle elenen: {len(elenen)}")
    CIKTI.mkdir(parents=True, exist_ok=True)
    with open(CIKTI / "elenenler.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["freesound_id", "neden", "sorgu", "sure_sn", "ad", "etiketler"])
        for fid, (neden, q, s) in elenen.items():
            w.writerow([fid, neden, q, round(s["duration"], 1), s["name"], " ".join(s["tags"])])
    return bulunan

def main():
    bulunan = ara()
    toplam = sum(s["duration"] for s in bulunan.values())
    yeni = [s for s in bulunan.values() if s["yeni"]]
    print(f"\nSecilen: {len(bulunan)} kayit ({len(yeni)} yeni), toplam {toplam/60:.1f} dk")
    CIKTI.mkdir(parents=True, exist_ok=True)
    with open(CIKTI / "adaylar.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["freesound_id", "yeni", "sure_sn", "ad", "etiketler", "sorgu", "link"])
        for s in sorted(bulunan.values(), key=lambda s: (not s["yeni"], s["id"])):
            w.writerow([s["id"], "yeni" if s["yeni"] else "mevcut", round(s["duration"], 1),
                        s["name"], " ".join(s["tags"]), s["sorgu"], f"https://freesound.org/s/{s['id']}/"])
    print("Adaylar ->", CIKTI / "adaylar.csv")
    if len(sys.argv) < 2 or sys.argv[1] != "indir":
        print("\nIndirmek icin:  python freesound_ara.py indir")
        return
    CIKTI.mkdir(parents=True, exist_ok=True)
    # Onceki listede olup bu aramada cikmayan (ama dosyasi duran) kayitlarin satirlari korunur
    eski_satirlar = []
    if (CIKTI / "liste.csv").exists():
        eski_satirlar = [r for r in csv.reader(open(CIKTI / "liste.csv", encoding="utf-8"))][1:]
    with open(CIKTI / "liste.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["freesound_id", "ad", "sure_sn", "kullanici", "lisans"])
        for r in eski_satirlar:
            if r and int(r[0]) not in bulunan and (CIKTI / f"{r[0]}.mp3").exists():
                w.writerow(r)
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
