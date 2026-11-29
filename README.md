# Ses Tanıyan Cihaz

İşitme engelli / ağır işiten bireyler için kritik ev seslerini (yangın/duman alarmı,
kapı zili, kapı çalma) ESP32-S3 üzerinde, internete bağlanmadan tanıyıp
titreşim + LED/OLED ile uyaran gömülü Edge AI (TinyML) cihazı. Lisans tasarım tezi.

> Durum: geliştirme aşamasında. Ses kayıt zinciri ve sürekli dinleme iskeleti çalışıyor.
> Model: 3 sınıf + arka plan, 1 sn pencere (pencere bazında test doğruluğu %75,8).
> Üstünde süreye dayalı bir karar katmanı var: ses duyulunca titreşim, ses ~8 sn sürerse
> ekranda "ALARM" (alarm zilden farklı olarak susmaz). Simülasyonda test kümesindeki
> 10 alarm kaydının 10'unda uyarı verildi. Sırada: modelin ve kuralın karta indirilmesi.

## Donanım
- ESP32-S3-DevKitC-1 N16R8 (16 MB flash, 8 MB PSRAM)
- INMP441 I2S MEMS mikrofon (VDD **yalnızca 3V3**)
- 0.96" SSD1306 I2C OLED, titreşim motoru modülü

| İşlev | GPIO |
|---|---|
| Mikrofon SCK / WS / SD | 5 / 6 / 7 (L/R → GND) |
| OLED SDA / SCL | 8 / 9 |
| Titreşim sinyal | 4 |

## Klasör yapısı
```
esp/                Arduino sketch'leri (klasör adı = .ino adı olmak ZORUNDA)
  kayit_akisi/      Mikrofon -> UART ham ses akışı (python/kaydet.py ile)
  static_buffer/    Edge Impulse kütüphanesini sabit veriyle test (Faz 0)
  canli_test_2a/    Mikrofon -> sınıflandırma, sırayla (1 sn kaydet, sonra sınıflandır)
  canli_test_2b/    Sürekli dinleme (çekirdek 0) + kayan pencere sınıflandırma (çekirdek 1)
python/             Bilgisayar tarafı betikler
  kaydet.py         Karttan UART ile WAV kaydı
  analiz.py         WAV kontrolü (hizalama, kırpma, DC, dBFS)
  freesound_indir.py  FSD50K'dan seçilen klipleri Freesound'dan indirir
  freesound_ara.py    Freesound'da gerçek duman alarmı kayıtlarını arar/indirir
  hazirla.py        Bütün kaynakları 16 kHz, 1 sn'lik etiketli parçalara çevirir
  ei_yukle.py       Parçaları Edge Impulse projesine yükler
  etiket_listesi.py FSD50K kliplerinin etiket kontrol listesi
  ei_test_tahminleri.py  Edge Impulse test sonuçlarını (pencere olasılıkları) CSV'ye indirir
  karar_simulasyonu.py   Karar katmanını (süreye dayalı yükseltme) test tahminleri üzerinde,
                         kayıt (olay) bazında ölçer
```

## Ses kayıt zinciri
`INMP441 → I2S 32-bit → raw >> 11 → DC engelleyici (a = 0,995) → × GAIN 0.1 → ±32767 kırp → [0xAA 0x55] + 512 örnek → UART 460.800`

Örnekleme 16 kHz, mono, 16-bit. Paket başındaki `0xAA 0x55` işareti, alıcının
bir örneğin ortasından okumaya başlamasını (byte kayması) önler.

## Kullanım
1. Arduino IDE (ESP32 core 3.x), kart: **ESP32S3 Dev Module**, PSRAM: **OPI PSRAM**,
   Flash: **16MB / QIO**, USB CDC On Boot: **Disabled**. `esp/kayit_akisi` yüklenir.
2. Sanal ortam (kütüphaneler genel Python'a kurulmaz):
   `python -m venv .venv` → `.venv\Scripts\activate` → `pip install -r python/requirements.txt`
3. Serial Monitor KAPALI iken: `python python/kaydet.py etiket` → 5 sn kayıt.
   WAV dosyaları depo **dışına** (`../Kayitlar/yeni/`) yazılır; yolu `kaydet.py`
   içindeki `KLASOR` satırından değiştirebilirsiniz.

## Veri hattı (model eğitimi için)
Veri setleri ve anahtarlar depo **dışında**, bir üst klasörde (`../Veri/`, `../*_anahtar.txt`).
1. ESC-50 ve FSD50K etiket dosyaları elle indirilir (`../Veri/ESC-50-master/`, `../Veri/FSD50K/`).
2. `freesound_indir.py` ve `freesound_ara.py indir` — Freesound API anahtarı: `../freesound_anahtar.txt`.
3. `hazirla.py` → `../Veri/hazir_v3/{train,test}/<etiket>.<kaynak>.<no>.wav`
   (16 kHz mono, seviye kayıtlarımıza yaklaştırılır, sessiz parçalar atılır, eğitim/test kayıt bazında).
4. `ei_yukle.py` — Edge Impulse proje API anahtarı: `../ei_anahtar_<proje>.txt`.
5. Studio'da test (Classify all) → `ei_test_tahminleri.py` → `../Veri/test_tahminleri_<proje>.csv`
   → `karar_simulasyonu.py` → `../Olcumler/karar_simulasyonu_<sürüm>.txt`.
Kullanılan veri setleri: ESC-50 (Piczak, 2015), FSD50K (Fonseca vd., 2022), Freesound.org.

## Edge Impulse notu
ESP32-S3'te ESP-NN hızlandırması sinir ağı çıktısını bozuyordu. Kütüphanenin
`src/edge-impulse-sdk/classifier/ei_classifier_config.h` dosyasında
`#ifndef EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN` satırının üstüne
`#define EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN 0` eklenir (her yeni kütüphane kurulumunda).

## Depoda bilerek olmayanlar
Ses kayıtları ve veri setleri (kişisel veri / büyük), API anahtarları,
Edge Impulse `.zip` çıktıları (yeniden üretilebilir).
