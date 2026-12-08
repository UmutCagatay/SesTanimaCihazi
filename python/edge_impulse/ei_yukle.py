"""Hazirlanmis parcalari (varsayilan: hazir_v3) Edge Impulse projesine yukler (edge-impulse-uploader ile).

Neden bu betik: Windows'ta uploader "*.wav" kalibini kendisi acmiyor; binlerce dosya adi da
tek komuta sigmiyor (cmd siniri ~8.000 karakter). Betik dosyalari klasorun icinden,
sadece adlariyla ve 80'erli gruplar halinde uploader'a verir.

Kullanim:  python ei_yukle.py [klasor] [anahtar_dosyasi]
           varsayilan: hazir_v3  ei_anahtar_model2.txt   (SesTanima-Model2 projesi, 3 sinif + arka plan)
           Model3:     python ei_yukle.py hazir_v5 ei_anahtar_model3.txt   (SesTanima-Model3)
           eski proje: python ei_yukle.py hazir_v2 ei_anahtar.txt (klasor Veri/hazir/, anahtar anahtarlar/)  (SesTanima-Model1)
- Proje API anahtari: C:\\Projeler\\Tasarim\\anahtarlar\\<anahtar_dosyasi> (tek satir, depo DISINDA)
  (Studio -> proje -> Dashboard -> Keys). Anahtar hangi projeninse oraya yuklenir.
- Etiket dosya adinin ilk kismindan okunur (alarm.xxx.wav -> alarm).
- Yarida kalirsa tekrar calistir: uploader ayni dosyayi ikinci kez yuklemez.
"""
import shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # python\ -> ortak yollar.py
import yollar as Y
TASARIM = Y.TASARIM
KLASOR = Y.HAZIR / (sys.argv[1] if len(sys.argv) > 1 else "hazir_v3")
ANAHTAR = Y.anahtar(sys.argv[2] if len(sys.argv) > 2 else "ei_anahtar_model2.txt")
GRUP = 80     # Windows cmd satir siniri ~8.000 karakter -> kisa adlar + kucuk grup

def main():
    print("Klasor:", KLASOR)
    uploader = shutil.which("edge-impulse-uploader")
    if not uploader:
        sys.exit("edge-impulse-uploader bulunamadi (npm ile kurulu olmali).")
    for bolum, kategori in (("train", "training"), ("test", "testing")):
        klasor = KLASOR / bolum
        dosyalar = sorted(p.name for p in klasor.glob("*.wav"))
        print(f"\n== {bolum}: {len(dosyalar)} dosya ==")
        for i in range(0, len(dosyalar), GRUP):
            grup = dosyalar[i:i + GRUP]
            k = subprocess.run([uploader, "--api-key", ANAHTAR, "--category", kategori, *grup],
                               cwd=klasor, capture_output=True, text=True, encoding="utf-8", errors="replace")
            son = [s for s in k.stdout.splitlines() if s.strip()][-1:] or ["(cikti yok)"]
            print(f"  {min(i + GRUP, len(dosyalar))}/{len(dosyalar)}  {son[0]}")
            if k.returncode != 0 or not k.stdout.strip():
                print(k.stdout[-1500:], k.stderr[-1500:])
                sys.exit("Hata: yukleme durdu. Ciktiyi kontrol et.")
    print("\nBitti. Studio -> Data acquisition'da sinif sayilarini kontrol et.")

if __name__ == "__main__":
    main()
