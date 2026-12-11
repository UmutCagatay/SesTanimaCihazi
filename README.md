# Ses Tanıyan Cihaz

İşitme engelli / ağır işiten bireyler için kritik ev seslerini (yangın/duman alarmı,
kapı zili, kapı çalma) ESP32-S3 üzerinde, internete bağlanmadan tanıyıp
titreşim + LED/OLED ile uyaran gömülü Edge AI (TinyML) cihazı. Lisans tasarım tezi.

> Durum: prototip düzenek tamamlandı (Aralık 2026). Model (3 sınıf + arka plan, 1 sn pencere, int8)
> hazır veri setleri ve cihazın kendi mikrofonuyla alınan kayıtlarla eğitildi, kartta çalışıyor.
> Üstünde süreye dayalı bir karar katmanı var: ses duyulunca titreşim + ekranda sesin adı,
> tonlu ses ~8 sn sürerse ekranda "ALARM!" (alarm zilden farklı olarak susmaz). Ekran ve titreşim
> yalnız uyarı anında çalışır.

## Donanım
- ESP32-S3-DevKitC-1 N16R8 (16 MB flash, 8 MB PSRAM)
- INMP441 I2S MEMS mikrofon (VDD **yalnızca 3V3**)
- 0.96" SSD1306 I2C OLED, titreşim motoru modülü

| İşlev | GPIO |
|---|---|
| Mikrofon SCK / WS / SD | 5 / 6 / 7 (L/R → GND) |
| OLED SDA / SCL | 8 / 9 |
| Titreşim sinyal | 21 |

## Klasör yapısı
```
esp/                  Arduino sketch'leri (klasör adı = .ino adı olmak ZORUNDA)
  kayit_akisi/        Mikrofon -> UART ham ses akışı (python/kayit/kaydet.py ile)
  cihaz/              Cihaz yazılımı: model + yüksek geçiren süzgeç (hpf.h) + karar kuralı (karar.h)
                      + titreşim ve OLED (yalnız uyarı anında)
  zemin_testi/        kayit_akisi ile aynı ses akışı + OLED / motor açık (zemin ölçümü)
  static_buffer/      Edge Impulse kütüphanesini sabit veriyle test (Faz 0)
  canli_test_2a/ 2b/  İlk canlı testler (Faz 0)
pc/                   Aynı modeli ve süzgeci bilgisayarda WAV üzerinde çalıştıran program
test/karar_test.c     karar.h'yi bilgisayarda çalıştırır (Python simülasyonuyla karşılaştırma)
python/
  yollar.py           Bütün klasör yolları tek yerde (depo dışındaki veri/kayıt klasörleri)
  veri_hazirlama/     Veri setlerinden klip seçme/indirme, eğitim parçalarına dönüştürme (hazirla.py)
  kayit/              Cihazla kayıt (kaydet.py), çalma listeleri, otomatik etiketleme, kayıt kontrolü
  olcum/              Kayıtlarda model + karar kuralı ölçümü (olc.py), karar kuralı simülasyonu
  edge_impulse/       Edge Impulse'a yükleme, test tahminlerini indirme
```
Betikler depo kökünden çalıştırılır, örnek: `python python/kayit/kaydet.py etiket 5`.

## Ses kayıt zinciri
`INMP441 → I2S 32-bit → raw >> 11 → DC engelleyici (a = 0,995) → × GAIN 0.1 → ±32767 kırp → [0xAA 0x55] + 512 örnek → UART 460.800`

Örnekleme 16 kHz, mono, 16-bit. Paket başındaki `0xAA 0x55` işareti, alıcının
bir örneğin ortasından okumaya başlamasını (byte kayması) önler.

## Kullanım
1. Arduino IDE (ESP32 core 3.x), kart: **ESP32S3 Dev Module**, PSRAM: **OPI PSRAM**,
   Flash: **16MB / QIO**, USB CDC On Boot: **Disabled**. `esp/kayit_akisi` yüklenir.
2. Sanal ortam (kütüphaneler genel Python'a kurulmaz):
   `python -m venv .venv` → `.venv\Scripts\activate` → `pip install -r python/requirements.txt`
3. Serial Monitor KAPALI iken: `python python/kayit/kaydet.py etiket` → 5 sn kayıt.
   WAV dosyaları depo **dışına** (`../Kayitlar/yeni/`) yazılır; klasörler `python/yollar.py`'de.

## Veri hattı (model eğitimi için)
Veri setleri, kayıtlar ve API anahtarları depo **dışında**, bir üst klasörde (yollar: `python/yollar.py`):
`../Veri/ham/` (indirilen setler) · `../Veri/kararlar/` (elle verilen veri kararları) ·
`../Veri/hazir/` (üretilen parçalar) · `../Kayitlar/` (test / dogrulama / egitim) · `../anahtarlar/`.
1. ESC-50 ve FSD50K etiket dosyaları elle indirilir (`../Veri/ham/`).
2. `veri_hazirlama/freesound_indir.py`, `freesound_ara.py indir` — Freesound API anahtarı `../anahtarlar/`.
3. `veri_hazirlama/hazirla.py` → `../Veri/hazir/<sürüm>/{train,test}/<etiket>.<kaynak>.<no>.wav`
   (16 kHz mono, yüksek geçiren süzgeç, seviye kayıtlarımıza yaklaştırılır, sessiz parçalar atılır,
   eğitim/test kayıt bazında).
4. `edge_impulse/ei_yukle.py` — Edge Impulse proje API anahtarı `../anahtarlar/`.
5. Cihaz kayıtları: `kayit/calma_listesi.py` → `kayit/kaydet.py` → `kayit/etiketle.py` → `olcum/olc.py`.
Kullanılan veri setleri: ESC-50 (Piczak, 2015), FSD50K (Fonseca vd., 2022), Freesound.org,
Common Voice Türkçe (Mozilla).

## Edge Impulse notu
ESP32-S3'te ESP-NN hızlandırması sinir ağı çıktısını bozuyordu. Kütüphanenin
`src/edge-impulse-sdk/classifier/ei_classifier_config.h` dosyasında
`#ifndef EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN` satırının üstüne
`#define EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN 0` eklenir (her yeni kütüphane kurulumunda).

## Depoda bilerek olmayanlar
Ses kayıtları ve veri setleri (kişisel veri / büyük), API anahtarları,
Edge Impulse `.zip` çıktıları (yeniden üretilebilir).

## Lisans
Bu depodaki kod MIT lisansıyla paylaşılır (`LICENSE`). İstisna: `esp/static_buffer/static_buffer.ino`
Edge Impulse'un örnek kodudur ve kendi Apache 2.0 lisans başlığını taşır. Edge Impulse SDK'sı ve
kullanılan veri setleri depoda yoktur; kendi lisanslarına tabidir.
