"""Butun hazir veri kaynaklarini Freesound ID ile tek tabloda toplar ve sizinti kontrolu yapar.

Kaynaklar: ESC-50 (src_file), FSD50K_secim (Model2: alarm/zil/kapi/siren), freesound_alarm,
FSD50K_arka_plan (secim.csv), kapi_temizlik.csv kararlari.
hazirla.py egitim/test ayrimini kaynak anahtariyla (fs<ID>) yapar -> ayni ID her yerde ayni tarafa
duser. Bu tablo (1) ayni ID'nin birden cok sinifta olup olmadigini, (2) ID'nin hazirla.py'ye gore
tarafini, (3) elle taraf degistirilen istisnalari gosterir.

Kullanim: python freesound_id_tablosu.py   ->  Veri/kararlar/freesound_id_tablosu.csv
"""
import csv, sys, zlib, collections
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
VERI = Y.HAM

def taraf(fid):  # hazirla.py bolum() ile ayni (alarm disi siniflar)
    return "test" if zlib.crc32(f"fs{fid}".encode()) % 5 == 0 else "train"

def main():
    kayit = collections.defaultdict(list)   # id -> [(kaynak, sinif)]
    with open(VERI / "ESC-50-master" / "meta" / "esc50.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            kayit[r["src_file"]].append(("ESC-50", r["category"]))
    for p in (VERI / "FSD50K_secim").glob("*/*.mp3"):
        kayit[p.stem].append(("FSD50K_secim", p.parent.name))
    for p in (VERI / "freesound_alarm").glob("*.mp3"):
        kayit[p.stem].append(("freesound_alarm", "alarm"))
    with open(VERI / "FSD50K_arka_plan" / "secim.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            kayit[r["freesound_id"]].append(("FSD50K_arka_plan", r["klasor"]))
    karar = {}
    with open(Y.KARARLAR / "kapi_temizlik.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            karar[r["freesound_id"]] = r["karar"]
    cakisma = []
    with open(Y.KARARLAR / "freesound_id_tablosu.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["freesound_id", "kaynaklar", "siniflar", "taraf_hazirla", "kapi_temizlik_karari"])
        for fid in sorted(kayit, key=lambda x: int(x) if x.isdigit() else 0):
            k = kayit[fid]
            w.writerow([fid, "|".join(sorted({a for a, _ in k})), "|".join(sorted({b for _, b in k})),
                        taraf(fid), karar.get(fid, "")])
            if len({a for a, _ in k}) > 1 or len(k) > 1:
                cakisma.append((fid, k))
    print("Toplam ID:", len(kayit))
    print("Birden cok kaynakta / sinifta gecen ID:", len(cakisma))
    for fid, k in cakisma[:40]:
        print(" ", fid, k, taraf(fid))

if __name__ == "__main__":
    main()
