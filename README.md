# SesTanimaCihazi

**İşitme Engelli Bireyler İçin Gömülü Yapay Zekâ Tabanlı Ev Sesi Tanıma ve Uyarı Cihazı**

İşitme engelli ve ağır işiten bireyler için evdeki kritik sesleri (**alarm**, **kapı zili**, **kapı çalma**)
tanıyıp kullanıcıyı **titreşim** ve **OLED ekranda sesin adıyla** uyaran gömülü yapay zekâ (TinyML) cihazı.
Ses tanıma tamamen bir ESP32-S3 mikrodenetleyicisinin üzerinde, **internete bağlanmadan** yapılır;
ses kaydedilmez ve cihazdan dışarı çıkmaz.

Sakarya Üniversitesi Bilgisayar Mühendisliği, BSM 401 Bilgisayar Mühendisliği Tasarımı dersi
kapsamında geliştirilmiş bir **prototip düzenektir** (2026-2027 Güz).

## Nasıl çalışır

```
INMP441 mikrofon (I2S, 16 kHz)
  → 30 Hz yüksek geçiren süzgeç
  → 1 sn pencere, 0,5 sn adımla
  → log-mel enerji özellikleri (MFE, 40 bant)
  → 1D CNN (int8): alarm / kapı zili / kapı çalma / arka plan olasılıkları
  → karar katmanı
  → titreşim motoru + OLED ekran
```

- **Model:** 16 ve 32 filtreli iki evrişim katmanlı küçük bir 1D CNN; Edge Impulse ile eğitilip int8'e
  dönüştürüldü. Kartta bir pencere ~0,2 sn'de işlenir (MFE ~52 ms + model ~148 ms).
- **Karar katmanı** (`esp/cihaz/karar.h`): son 3 pencerenin en az 2'sinde bir hedef ses görülürse uyarı
  başlar (sürekli titreşim + ekranda `ALARM`, `KAPI ZİLİ` ya da `KAPI`). Tonlu ses (alarm ya da zil)
  ~8 sn sürerse uyarı **`ALARM!`** olur ve titreşim kesikli hâle gelir; böylece belirli bir bip desenine
  bağlı kalmadan sürekli tonla öten alarmlar da ayrılır. Ses bitince uyarı kapanır.
- Ses yakalama ayrı bir çekirdekte durmadan çalışır; model hesaplarken ses kaybolmaz.
- Ekran ve titreşim yalnız uyarı anında açılır (ekranın elektriksel gürültüsü mikrofona geçiyordu).

## Sonuçlar

Cihazın kendi mikrofonuyla, eğitimde kullanılmayan bir hoparlörle ve farklı bir odada alınan test
kayıtlarında son modelin (Model3b) sonuçları:

| Ölçüt | Sonuç |
|---|---|
| Alarm tespiti (0,7 m / 2,5 m) | 10/10 · 10/10 |
| `ALARM!` yükseltmesi (0,7 m / 2,5 m) | 8/8 · 6/8 |
| Kapı zili tespiti (0,7 m / 2,5 m) | 18/20 · 7/20 |
| Kapı çalma tespiti (içeriden / dışarıdan) | 10/10 · 15/15 |
| Yanlış uyarı: sessiz ortam / fan sesi | 0 / dk |
| Yanlış uyarı: konuşma sırasında | 3,70 / dk (ilk modelde 15,49) |

İlk uyarı alarm başladıktan ~1–1,5 sn sonra verilir. **Sınırlamalar:** uzakta çalan kapı zili sıklıkla
kaçırılır; konuşma sırasında kısa yanlış uyarılar sürer; kayıtlar tek bir evde ve tek konuşmacıyla
alındı, örnek sayıları küçüktür; cihaz işitme engelli kullanıcılarla denenmedi. Ayrıntılar tez
kitapçığındadır.

## Donanım

| Bileşen | Model |
|---|---|
| Mikrodenetleyici | ESP32-S3-DevKitC-1 N16R8 (16 MB flash, 8 MB PSRAM) |
| Mikrofon | INMP441 I2S MEMS (VDD **yalnızca 3,3 V**) |
| Ekran | 0,96" SSD1306 I2C OLED |
| Titreşim | Sürücülü titreşim motoru modülü |
| Besleme | USB (bilgisayar ya da taşınabilir şarj cihazı) |

| Bağlantı | ESP32-S3 GPIO |
|---|---|
| Mikrofon SCK / WS / SD | 5 / 6 / 7 (L/R → GND) |
| OLED SDA / SCL | 8 / 9 |
| Titreşim sinyali | 21 |

Bütün modüller 3,3 V ile beslenir. Titreşim motoru, titreşimi mikrofona iletmemesi için
breadboard'un dışında durmalıdır.

## Cihazı çalıştırma

1. **Arduino IDE** + ESP32 Arduino çekirdeği 3.x. Kart ayarları: **ESP32S3 Dev Module** ·
   PSRAM **OPI PSRAM** · Flash **16MB**, mode **QIO** · USB CDC On Boot **Disabled**.
2. Kütüphaneler: **Adafruit SSD1306** ve **Adafruit GFX** (Library Manager).
3. **Model kütüphanesi depoda yok.** `esp/cihaz/cihaz.ino`, Edge Impulse'un ürettiği
   `SesTanima-Model3b_inferencing` Arduino kütüphanesini kullanır; eğitim verisi kişisel ses kayıtları
   ve lisansı yeniden dağıtıma uygun olmayan klipler içerdiği için model paylaşılmamıştır. Kendi modelini
   üretmek için: aşağıdaki veri hattıyla veriyi hazırla → Edge Impulse'ta 1 sn pencere, MFE ve 1D CNN
   ile eğit → *Deployment → Arduino library → Quantized (int8)* → zip'i Arduino'ya ekle →
   `cihaz.ino`'daki `#include` satırını kendi kütüphanenin adına göre değiştir.
   Sınıf adları `alarm`, `kapi_zili`, `kapi_calma` ve arka plan olmalıdır (karar katmanı sınıfları adla eşler).
4. **ESP-NN'i kapat:** ESP32-S3'te Edge Impulse'un ESP-NN hızlandırması yanlış model çıktısı veriyor.
   Kütüphanenin `src/edge-impulse-sdk/classifier/ei_classifier_config.h` dosyasında
   `#ifndef EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN` satırının üstüne şunu ekle (her yeni kurulumda):
   ```c
   #define EI_CLASSIFIER_TFLITE_ENABLE_ESP_NN 0
   ```
5. `esp/cihaz` sketch'ini derleyip yükle. Seri monitör (115200 baud) her pencerenin olasılıklarını ve
   `>>> UYARI / ALARM! / BITTI` satırlarını gösterir; `cikis kapali` / `cikis acik` komutları ekran ve
   motoru kapatır / açar, `ekran dene` ekranı sınar.

## Depo yapısı

```
esp/
  cihaz/              Cihaz yazılımı: model + yüksek geçiren süzgeç (hpf.h) + karar katmanı (karar.h)
                      + titreşim ve OLED
  kayit_akisi/        Mikrofondan bilgisayara ham ses akışı (UART; python/kayit/kaydet.py ile kayıt)
  zemin_testi/        kayit_akisi + OLED / motor açık (ekran ve motor gürültüsünün ölçümü)
  static_buffer/      Edge Impulse kütüphanesinin sabit veriyle sınanması (ilk deneme)
  canli_test_2a/ 2b/  İlk canlı testler (cihaz.ino'nun öncülleri)
pc/                   Aynı int8 modeli ve süzgeci bilgisayarda (Linux / WSL) WAV üzerinde çalıştırır
test/karar_test.c     karar.h'yi bilgisayarda çalıştırır (kart ve bilgisayar kararlarının karşılaştırılması)
python/
  yollar.py           Bütün klasör yolları tek yerde (depo dışındaki veri / kayıt klasörleri)
  veri_hazirlama/     Veri setlerinden klip seçme / indirme, eğitim parçalarına dönüştürme (hazirla.py)
  kayit/              Cihazla kayıt (kaydet.py), çalma listeleri, etiketleme, kayıt kontrolü
  olcum/              Kayıtlarda model + karar katmanı ölçümü (olc.py), karar katmanı simülasyonu
  edge_impulse/       Edge Impulse'a yükleme, test tahminlerini indirme
```

Arduino'da sketch klasörünün adı `.ino` dosyasının adıyla aynı olmak zorundadır.

## Veri ve eğitim hattı

Python betikleri bir sanal ortamda çalıştırılır (kütüphaneler genel Python'a kurulmaz):

```
python -m venv .venv
.venv\Scripts\activate
pip install -r python/requirements.txt
```

Betikler depo kökünden çalıştırılır. Veri setleri, kayıtlar ve API anahtarları depo **dışında**, bir üst
klasörde durur (yollar `python/yollar.py`'de): `../Veri/ham/` (indirilen setler) · `../Veri/kararlar/`
(elle verilen veri kararları) · `../Veri/hazir/` (üretilen parçalar) · `../Kayitlar/` · `../anahtarlar/`.

1. ESC-50 ve FSD50K etiket dosyaları elle indirilir; Freesound klipleri `veri_hazirlama/freesound_indir.py`
   ve `freesound_ara.py` ile (Freesound API anahtarı gerekir).
2. `veri_hazirlama/hazirla.py` → `../Veri/hazir/<sürüm>/{train,test}/<etiket>.<kaynak>.<no>.wav`:
   16 kHz mono, 30 Hz yüksek geçiren süzgeç (cihazdakinin aynısı), seviye değişimi, konuşma / ev sesi /
   fan sesiyle karıştırma, 1 sn parçalara bölme; aynı kayıttan gelen parçalar hep aynı tarafta.
   Sabit rastgelelik başlangıç değeriyle çalışır, aynı girdiden aynı çıktıyı üretir.
3. `edge_impulse/ei_yukle.py` ile Edge Impulse'a yükleme (proje API anahtarı gerekir).
4. Cihazla kayıt: `esp/kayit_akisi` yüklenir, seri monitör kapalıyken
   `kayit/calma_listesi.py` → `kayit/kaydet.py` → `kayit/etiketle.py`.
5. Ölçüm: `pc/` çalıştırıcısı derlenir (`make L=<kütüphane>/src`), `olcum/olc.py` kayıtlarda model +
   karar katmanını çalıştırıp olay bazında sonuç verir.

Kayıt zinciri (kart → bilgisayar):
`INMP441 → I2S 32 bit → >> 11 → DC engelleyici → × 0,1 → ±32767 kırp → [0xAA 0x55] + 512 örnek → UART 460.800`.
Paket başındaki `0xAA 0x55` işareti, alıcının bir örneğin ortasından okumaya başlamasını önler.

**Kullanılan veri setleri:** ESC-50 (Piczak, 2015), FSD50K (Fonseca vd., 2022), Freesound.org,
Common Voice Türkçe (Mozilla). Bir kısmı ticari kullanıma izin vermeyen Creative Commons lisanslıdır.

## Depoda bilerek olmayanlar

Ses kayıtları ve veri setleri (kişisel veri / büyük boyut), eğitilmiş model ve Edge Impulse çıktıları,
API anahtarları.

## Lisans

Bu depodaki kod MIT lisansıyla paylaşılır (`LICENSE`). İstisna: `esp/static_buffer/static_buffer.ino`
Edge Impulse'un örnek kodudur ve kendi Apache 2.0 lisans başlığını taşır. Edge Impulse SDK'sı ve
kullanılan veri setleri depoda yoktur; kendi lisanslarına tabidir.
