# Ses Tanıyan Cihaz

İşitme engelli / ağır işiten bireyler için kritik ev seslerini (yangın/duman alarmı,
siren, kapı zili, kapı çalma) ESP32-S3 üzerinde, internete bağlanmadan tanıyıp
titreşim + LED/OLED ile uyaran gömülü Edge AI (TinyML) cihazı. Lisans tasarım tezi.

> Durum: geliştirme aşamasında. Ses kayıt zinciri çalışıyor; model henüz eğitilmedi.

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
python/             Bilgisayar tarafı scriptler
```

## Ses kayıt zinciri
`INMP441 → I2S 32-bit → raw >> 11 → DC engelleyici (a = 0,995) → × GAIN 0.1 → ±32767 kırp → [0xAA 0x55] + 512 örnek → UART 460.800`

Örnekleme 16 kHz, mono, 16-bit. Paket başındaki `0xAA 0x55` işareti, alıcının
bir örneğin ortasından okumaya başlamasını (byte kayması) önler.

## Kullanım
1. Arduino IDE (ESP32 core 3.x), kart: **ESP32S3 Dev Module**, PSRAM: **OPI PSRAM**,
   Flash: **16MB / QIO**, USB CDC On Boot: **Disabled**. `esp/kayit_akisi` yüklenir.
2. `pip install -r python/requirements.txt`
3. Serial Monitor KAPALI iken: `python python/kaydet.py etiket` → 5 sn kayıt.
   WAV dosyaları depo **dışına** (`../Kayitlar/yeni/`) yazılır; yolu `kaydet.py`
   içindeki `KLASOR` satırından değiştirebilirsiniz.

## Edge Impulse notu
ESP32-S3'te ESP-NN hızlandırması sinir ağı çıktısını bozuyordu. Kütüphanenin
`src/edge-impulse-sdk/classifier/ei_classifier_config.h` dosyasında
`#ifndef EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN` satırının üstüne
`#define EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN 0` eklenir (her yeni kütüphane kurulumunda).

## Depoda bilerek olmayanlar
Ses kayıtları ve veri setleri (kişisel veri / büyük), Edge Impulse `.zip` çıktıları
(yeniden üretilebilir).
