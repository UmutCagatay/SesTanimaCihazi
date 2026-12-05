"""FSD50K'dan indirilen alarm / siren / kapi_zili kliplerinin Freesound bilgilerini
(baslik, etiketler, aciklama) listeler ve sinif tanimina gore on isaret koyar.
HICBIR DOSYAYI SILMEZ / TASIMAZ - sadece kontrol listesi uretir.

Kullanim:  python etiket_listesi.py
- API anahtari: C:\\Projeler\\Tasarim\\anahtarlar\\freesound_anahtar.txt (depo DISINDA)
- Girdi:  Veri\\ham\\FSD50K_secim\\liste.csv, Veri\\hazir\\hazir_v2\\{train,test}\\ (egitim/test tarafi icin)
- Cikti:  Veri\\kararlar\\etiket_kontrol.csv  (Excel icin ';' ayracli, UTF-8 BOM)
- Onbellek: Veri\\kararlar\\etiket_kontrol_onbellek.json (yarida kalirsa tekrar calistir: kaldigi yerden devam)
- Sinif tanimlari: PROJE_DOKUMANI.md Bolum 3 (v2.1)
"""
import csv, json, re, sys, time, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
VERI = Y.HAM
LISTE = VERI / "FSD50K_secim" / "liste.csv"
HAZIR = Y.HAZIR / "hazir_v2"     # 29 Kasim 2026 silindi; betik tarihce
CIKTI = Y.KARARLAR / "etiket_kontrol.csv"
ONBELLEK = Y.KARARLAR / "etiket_kontrol_onbellek.json"
ANAHTAR = Y.anahtar("freesound_anahtar.txt")
SINIFLAR = ["alarm", "siren", "kapi_zili"]

# On isaret kurallari (kucuk harf, TAM KELIME; '*' ile biten = kok, devami serbest:
# "beep*" -> beep, beeps, beeping). Sadece ON isaret - karar kullanicinin.
OLUMLU = {
    "alarm": ["smoke*", "detector*", "rauchmelder*", "beep*", "chirp*"],
    "siren": ["ambulance*", "police", "fire truck*", "fire engine*", "firetruck*",
              "emergency", "civil defen*", "air raid", "air-raid"],
    "kapi_zili": ["doorbell*", "door bell*", "door-bell*", "ding dong", "ding-dong", "dingdong"],
}
OLUMSUZ = {
    "alarm": ["bell*", "announc*", "voice*", "speech", "evacuat*", "siren*", "horn*",
              "klaxon*", "school", "prison", "burglar*", "car alarm*", "war", "fiction*",
              "game*", "sci-fi", "scifi", "synth*", "nuclear", "alarm clock*", "clock*",
              "buzzer*", "submarine*", "ship*", "spaceship*", "movie", "film"],
    "siren": ["door*", "alarm clock*", "car alarm*", "burglar*", "buzzer*", "game*", "synth*",
              "fiction*", "toy*", "mouth*", "vocal*", "imitat*", "voice*", "music*", "song*",
              "beep*", "clock*", "phone*", "reversing", "backing", "movie", "film"],
    "kapi_zili": ["dog*", "bark*", "voice*", "speech", "talk*", "alarm*", "siren*", "bicycle*",
                  "bike*", "church*", "school", "phone*", "music*", "song*", "knock*", "game*",
                  "synth*", "clock*", "shop*", "store*", "elevator*", "microwave*"],
}

def bul(kelimeler, metin):
    sonuc = []
    for k in kelimeler:
        kalip = r"\b" + re.escape(k.rstrip("*")) + ("" if k.endswith("*") else r"\b")
        if re.search(kalip, metin):
            sonuc.append(k)
    return sonuc

def api(url):
    istek = urllib.request.Request(url, headers={"Authorization": f"Token {ANAHTAR}"})
    with urllib.request.urlopen(istek, timeout=30) as r:
        return json.loads(r.read())

def taraf_bul():
    """hazir_v2 dosya adlarindan: freesound_id -> 'train' / 'test' / 'train+test'"""
    taraf = {}
    for bolum in ("train", "test"):
        for f in (HAZIR / bolum).glob("*.wav"):
            m = re.match(r"^[^.]+\.fs(\d+)_", f.name)
            if m:
                taraf.setdefault(m.group(1), set()).add(bolum)
    return {k: "+".join(sorted(v)) for k, v in taraf.items()}

def on_isaret(sinif, metin):
    olumlu = bul(OLUMLU[sinif], metin)
    olumsuz = bul(OLUMSUZ[sinif], metin)
    if olumsuz:
        return "SUPHELI", "olumsuz: " + ", ".join(olumsuz) + (" | olumlu: " + ", ".join(olumlu) if olumlu else "")
    if olumlu:
        return "uygun gorunuyor", "olumlu: " + ", ".join(olumlu)
    return "bilgi yetersiz", "anahtar kelime yok"

def main():
    taraf = taraf_bul()
    satirlar = [s for s in csv.DictReader(open(LISTE, encoding="utf-8")) if s["sinif"] in SINIFLAR]
    print("Kontrol edilecek klip:", len(satirlar))
    # Onbellek: API cevaplari alindikca kaydedilir; yarida kalirsa tekrar calistirinca devam eder.
    onbellek = json.loads(ONBELLEK.read_text(encoding="utf-8")) if ONBELLEK.exists() else {}
    cikti = []
    for i, s in enumerate(satirlar, 1):
        fid = s["freesound_id"]
        if fid not in onbellek:
            try:
                b = api(f"https://freesound.org/apiv2/sounds/{fid}/?fields=id,name,tags,description,duration")
                onbellek[fid] = [b.get("name") or "", " ".join(b.get("tags") or []),
                                 " ".join((b.get("description") or "").split())]
            except urllib.error.HTTPError as e:
                onbellek[fid] = [f"(HTTP {e.code})", "", ""]
                if e.code in (401, 429):
                    print("API hatasi", e.code, "- durduruldu."); del onbellek[fid]; break
            except Exception as e:
                print(f"  [{fid}] hata: {e!r}")
                continue                       # onbellege yazma -> sonraki calistirmada tekrar denenir
            ONBELLEK.write_text(json.dumps(onbellek, ensure_ascii=False), encoding="utf-8")
            time.sleep(1.1)   # dakikada 60 istek sinirinin altinda kal
        ad, etiket, acik = onbellek[fid]
        metin = f"{ad} {etiket} {acik}".lower()
        isaret, gerekce = on_isaret(s["sinif"], metin)
        cikti.append([s["sinif"], fid, taraf.get(fid, "-"), isaret, gerekce, ad, etiket,
                      acik[:200], s["sure_sn"][:5], s["fsd50k_etiketler"],
                      f"https://freesound.org/s/{fid}/"])
        if i % 25 == 0:
            print(f"{i}/{len(satirlar)}")
    sira = {"SUPHELI": 0, "bilgi yetersiz": 1, "uygun gorunuyor": 2}
    cikti.sort(key=lambda r: (SINIFLAR.index(r[0]), sira[r[3]], r[1]))
    with open(CIKTI, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["sinif", "freesound_id", "taraf", "on_isaret", "gerekce", "baslik",
                    "etiketler", "aciklama_ilk200", "sure_sn", "fsd50k_etiketler", "link"])
        w.writerows(cikti)
    for sinif in SINIFLAR:
        r = [c for c in cikti if c[0] == sinif]
        print(f"{sinif}: {len(r)} klip | " + " | ".join(
            f"{k}={sum(1 for c in r if c[3] == k)}" for k in sira))
    print("Yazildi:", CIKTI)

if __name__ == "__main__":
    main()
