r"""Projenin butun klasor yollari tek yerde. Bir klasorun yeri degisirse YALNIZ bu dosya degisir.

Betiklerin basinda:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> yollar.py
    import yollar as Y

Klasor yapisi (5 Aralik 2026). Kod deposu disindaki her sey kisiseldir, depoya GIRMEZ:
  <proje kok>\
    SesTanimaCihazi\        kod (git deposu)
      esp\                  Arduino sketch'leri
      pc\                   PC model calistirici (C++)
      test\                 karar kurali C testi
      python\yollar.py      bu dosya
      python\veri_hazirlama\  veri setlerini indirme, secme, egitim parcalarina donusturme (hazirla.py)
      python\kayit\         cihazla kayit, calma listeleri, etiketleme, kayit kontrolu
      python\olcum\         olcum (olc.py), karar kurali simulasyonu ve dogrulamasi
      python\edge_impulse\  Edge Impulse'a yukleme, test tahminlerini indirme
    Kayitlar\               kendi mikrofonumuzla kayitlar - klasor adi = ROL
      test\                 EGITIME ASLA (oturum1\ = test kaydi, ek_konusma\)
      dogrulama\            egitime girmez; yalniz ayar ve model secimi
      egitim\               Model3 egitimine girer
      tani_deneme\          hicbir yere girmez (teshis, deneme; noise_floor dahil)
      calma_listeleri\      test\ egitim\ dogrulama\ deneme\
      yeni\                 kaydet.py varsayilani (gecici)
    Veri\ham\               indirilen veri setleri (ESC-50, FSD50K, Freesound, Common Voice) - dokunulmaz
    Veri\kararlar\          elle verilen veri kararlari ve kontrol listeleri (CSV)
    Veri\hazir\             uretilen egitim parcalari (hazir_v3, hazir_v5)
    Olcumler\               olcum raporlari, karneler (faz faz)
    Modeller\               Edge Impulse model zip'leri
    anahtarlar\             API anahtarlari (tek satirlik .txt)
"""
from pathlib import Path

DEPO = Path(__file__).resolve().parents[1]
TASARIM = DEPO.parent
ESP = DEPO / "esp"

VERI = TASARIM / "Veri"
HAM = VERI / "ham"
KARARLAR = VERI / "kararlar"
HAZIR = VERI / "hazir"

KAYITLAR = TASARIM / "Kayitlar"
KAYIT_TEST = KAYITLAR / "test"
KAYIT_DOGRULAMA = KAYITLAR / "dogrulama"
KAYIT_EGITIM = KAYITLAR / "egitim"
KAYIT_TANI = KAYITLAR / "tani_deneme"
CALMA = KAYITLAR / "calma_listeleri"

OLCUMLER = TASARIM / "Olcumler"
MODELLER = TASARIM / "Modeller"
ANAHTARLAR = TASARIM / "anahtarlar"

def anahtar(dosya_adi):
    """anahtarlar/<dosya_adi> icindeki tek satirlik API anahtari."""
    return (ANAHTARLAR / dosya_adi).read_text(encoding="utf-8").strip()
