"""FSD50K'dan arka plan icin konusma + ev sesi klipleri secer (indirmez).

Kural: klibin etiketlerinde (ana + ham "collection") hedef ses, zile/alarma benzeyen
ses, tok ses ya da sarki/muzik etiketlerinden biri varsa klip alinmaz. Her siniftan
sinirli sayida, rastgele (sabit tohum). Bir klip yalniz bir sinifa girer.
Sizinti: Model2'de kullanilan FSD50K klipleri (Veri/ham/FSD50K_secim/liste.csv), Freesound alarm
klipleri ve ESC-50'deki Freesound kayitlari disarida.

Kullanim: python arka_plan_secim.py
Cikti:    Veri/ham/FSD50K_arka_plan/secim.csv  (indirme: arka_plan_indir.py)
"""
import csv, random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
VERI = Y.HAM                      # indirilen veri setleri (Veri/ham)
FSD = VERI / "FSD50K"
CIKTI = VERI / "FSD50K_arka_plan"
TOHUM = 2026

DISLA = set("""Knock Door Doorbell Ding-dong Alarm Alarm_clock Car_alarm Fire_alarm Siren
Ambulance_(siren) Civil_defense_siren Fire_engine_and_fire_truck_(siren) Police_car_(siren)
Bell Chime Wind_chime Church_bell Bicycle_bell Cowbell Jingle_bell Tubular_bells Clock Ringtone
Telephone Telephone_bell_ringing Telephone_dialing_and_DTMF Cellphone_buzz_and_vibrating_alert
Microwave_oven Buzz Buzzer Drawer_open_or_close Cupboard_open_or_close Slam Sliding_door
Thump_and_thud Tap Singing Male_singing Female_singing Child_singing Synthetic_singing Screaming
Music Musical_instrument Whistle Whistling Steam_whistle Train_whistle""".split())

# (klasor, FSD50K etiketi, adet) -- sira onemli: once ozel siniflar, sonra genel
SINIFLAR = [
    ("konusma_cocuk", "Child_speech_and_kid_speaking", 50),
    ("konusma_sohbet", "Conversation", 40),
    ("konusma_ugultu", "Chatter", 40),
    ("konusma_kalabalik", "Crowd", 30),
    ("konusma_bagirma", "Shout", 30),
    ("konusma_haykirma", "Yell", 20),
    ("konusma_fisilti", "Whispering", 20),
    ("konusma_kadin", "Female_speech_and_woman_speaking", 50),
    ("konusma_erkek", "Male_speech_and_man_speaking", 40),
    ("konusma_genel", "Speech", 80),
    ("gulme_kahkaha", "Laughter", 40),
    ("gulme_kikirdama", "Giggle", 20),
    ("gulme_kikir", "Chuckle_and_chortle", 15),
    ("ev_catal_bicak", "Cutlery_and_silverware", 30),
    ("ev_tabak_tencere", "Dishes_and_pots_and_pans", 30),
    ("ev_kizartma", "Frying_(food)", 20),
    ("ev_musluk", "Water_tap_and_faucet", 25),
    ("ev_lavabo", "Sink_(filling_or_washing)", 25),
    ("ev_sifon", "Toilet_flush", 20),
    ("ev_anahtar", "Keys_jangling", 20),
    ("ev_yazi_yazma", "Typing", 25),
    ("ev_bilgisayar_klavyesi", "Computer_keyboard", 20),
    ("ev_kalemle_yazma", "Writing", 20),
    ("ev_makas", "Scissors", 15),
    ("ev_fermuar", "Zipper_(clothing)", 15),
    ("ev_ayak_sesi", "Walk_and_footsteps", 25),
    ("ev_cigneme", "Chewing_and_mastication", 15),
    ("ev_vantilator", "Mechanical_fan", 25),
    ("ev_yazici", "Printer", 15),
    ("hava_yagmur", "Rain", 20),
    ("hava_ruzgar", "Wind", 20),
    ("hayvan_kopek", "Dog", 30),
    ("hayvan_kedi", "Cat", 15),
    ("hayvan_kus", "Bird", 15),
    ("insan_oksuruk", "Cough", 15),
    ("insan_hapsirik", "Sneeze", 10),
    ("insan_nefes", "Breathing", 15),
]

def kullanilan_idler():
    ids = set()
    with open(VERI / "FSD50K_secim" / "liste.csv", encoding="utf-8") as f:
        ids |= {r["freesound_id"] for r in csv.DictReader(f)}
    ids |= {p.stem for p in (VERI / "FSD50K_secim").rglob("*.mp3")}
    ids |= {p.stem for p in (VERI / "freesound_alarm").rglob("*.*")}
    with open(VERI / "ESC-50-master" / "meta" / "esc50.csv", encoding="utf-8") as f:
        ids |= {r["src_file"] for r in csv.DictReader(f)}
    return ids

def main():
    etiket, ham, bolum = {}, {}, {}
    for s in ("dev", "eval"):
        with open(FSD / "FSD50K.ground_truth" / f"{s}.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                etiket[r["fname"]] = set(r["labels"].split(",")); bolum[r["fname"]] = s
        with open(FSD / "FSD50K.metadata" / "collection" / f"collection_{s}.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                ham[r["fname"]] = set(r["labels"].split(","))
    yasak = kullanilan_idler()
    rnd = random.Random(TOHUM)
    alinan, satirlar = set(), []
    for klasor, ad, adet in SINIFLAR:
        aday = sorted(fid for fid, l in etiket.items()
                      if ad in l and not ((l | ham.get(fid, set())) & DISLA)
                      and fid not in yasak and fid not in alinan)
        rnd.shuffle(aday)
        sec = aday[:adet]
        alinan.update(sec)
        for fid in sec:
            satirlar.append((fid, klasor, ad, bolum[fid], ",".join(sorted(etiket[fid]))))
        print(f"{klasor:24s} aday {len(aday):5d}  secilen {len(sec):3d}")
    CIKTI.mkdir(parents=True, exist_ok=True)
    with open(CIKTI / "secim.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["freesound_id", "klasor", "sinif_etiketi", "fsd50k_bolum", "fsd50k_etiketler"])
        w.writerows(satirlar)
    print("Toplam:", len(satirlar), "| disarida tutulan (kullanilmis) ID:", len(yasak))

if __name__ == "__main__":
    main()
