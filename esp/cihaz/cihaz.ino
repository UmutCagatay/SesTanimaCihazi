// Faz 2 cihaz yazilimi (canli_test_2b iskeletinden)
// Model: SesTanima-Model2, impulse 1 (temel, 1 sn), int8
// Adim 2: karar kurali (karar.h) -> seri ciktida ">>> UYARI / ALARM! / BITTI" satirlari
// v2.13: kayit zincirinden sonra yuksek geciren suzgec (hpf.h; v2.17: 30 Hz, once 100 Hz)
//         (titresim ve OLED sonraki adimlarda)
//
// SUREKLI dinleme + kayan pencere ile siniflandirma
//
// Iki is, iki cekirdek:
//   Cekirdek 0 (dinleyici gorev): mikrofonu HIC durmadan okur, kayit zincirinden gecirir,
//                                 sonucu 2 sn'lik dongusel tampona (halka) yazar.
//   Cekirdek 1 (Arduino loop)    : her 500 ms'de (ADIM) halkadaki SON 1 sn'yi (W) kopyalar,
//                                 modele verir, sonucu yazar.
// Boylece model calisirken bile ses kaybolmaz; pencereler %50 ust uste biner (W=1 sn, S=0.5 sn).
//
// Kayit zinciri kayit_akisi.ino ile BIREBIR AYNI (egitim = kullanim kosulu):
//   raw >> 11  ->  DC engelleyici  ->  x GAIN  ->  +-32767 kirp
// Ardindan (yalniz cihazda, kayitlar suzgecsiz alinir):  ->  yuksek geciren (hpf.h, HPF_HZ = 30 Hz)  ->  +-32767 kirp
//
// Serial Monitor: 115200 baud. Ust kutuya bir sey yazip Enter'a basarsan
// (ornek: "sessizlik", "hazir kayit") ciktiya ayirici etiket satiri basilir.

#include <SesTanima-Model2_inferencing.h>
#include <ESP_I2S.h>
#include "karar.h"   // karar katmani (Dokuman Bolum 5); bilgisayarda test: python/karar_dogrula.py
#include "hpf.h"     // yuksek geciren suzgec (Dokuman Bolum 12); PC calistirici ayni dosyayi kullanir

I2SClass I2S;
#define I2S_SCK 5
#define I2S_WS  6
#define I2S_SD  7

#define GAIN 0.1f                    // kayit_akisi ile AYNI (net x3.2)
#define DC_A 0.995f                  // DC engelleyici katsayisi (~12.7 Hz)
#define ACILIS_ATLA (16000 * 3 / 2)  // acilista atilan ornek: 1.5 sn

#define FS    16000                              // ornekleme hizi
#define W     EI_CLASSIFIER_RAW_SAMPLE_COUNT     // pencere: 16000 ornek = 1 sn
#define ADIM  (FS / 2)                           // adim S: 8000 ornek = 0.5 sn
#define HALKA (2 * FS)                           // dongusel tampon: 32000 ornek = 2 sn (~64 KB)

static int16_t halka[HALKA];          // dinleyicinin yazdigi dongusel tampon
static int16_t pencere[W];            // modele verilen kopya (~32 KB)
static volatile uint32_t yazilan = 0; // acilistan beri halkaya yazilan TOPLAM ornek sayisi

// --- kayit zinciri (kayit_akisi ile ayni) ---
float dc_x1 = 0.0f, dc_y1 = 0.0f;
hpf_t hpf;   // setup()'ta hpf_kur ile kurulur
float dcEngelle(int32_t x) {
  float y = (float)x - dc_x1 + DC_A * dc_y1;
  dc_x1 = (float)x;
  dc_y1 = y;
  return y;
}

int16_t ornekOku() {
  int32_t raw = I2S.read();
  float y = dcEngelle(raw >> 11);
  int32_t v = (int32_t)(y * GAIN);
  if (v > 32767) v = 32767;
  if (v < -32768) v = -32768;
  return hpf_ornek(&hpf, (int16_t)v);   // kayit zinciri ciktisi -> suzgec
}

// --- Cekirdek 0: dinleyici gorev (hic durmaz) ---
void dinleyici(void *arg) {
  for (long i = 0; i < ACILIS_ATLA; i++) ornekOku();   // acilis kaymasi atlanir
  while (true) {
    halka[yazilan % HALKA] = ornekOku();
    yazilan = yazilan + 1;   // once ornek yazilir, sonra sayac artar
  }
}

static int sesVerisiniVer(size_t offset, size_t length, float *out_ptr) {
  numpy::int16_to_float(&pencere[offset], out_ptr, length);
  return 0;
}

uint32_t hedef = 0;        // bir sonraki pencerenin bittigi ornek numarasi
uint32_t pencereNo = 0;
uint32_t atlanan = 0;      // model yetisemedigi icin atlanan pencere sayisi (0 olmali)
uint32_t baslangicMs = 0;
uint32_t baslangicOrnek = 0;

karar_t karar;                     // karar katmani durumu
int iAlarm = -1, iZil = -1, iKapi = -1;   // sinif indeksleri (ilk sonucta etiket adindan bulunur)

static const char *tonAdi(uint8_t etiket) { return etiket == KR_ETIKET_ALARM ? "ALARM" : "KAPI ZILI"; }

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println();
  Serial.println("=== Faz 2 / cihaz: Model2 temel, W = 1 sn, S = 0.5 sn ===");
  ei_printf("Pencere: %d ornek, %d Hz, %d sinif\n",
            EI_CLASSIFIER_RAW_SAMPLE_COUNT, EI_CLASSIFIER_FREQUENCY, EI_CLASSIFIER_LABEL_COUNT);

  hpf_kur(&hpf, HPF_HZ, FS);   // dinleyici baslamadan once
  ei_printf("Suzgec: %.0f Hz yuksek geciren\n", HPF_HZ);

  I2S.setPins(I2S_SCK, I2S_WS, -1, I2S_SD);
  if (!I2S.begin(I2S_MODE_STD, FS, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO)) {
    Serial.println("HATA: I2S baslatilamadi");
    while (true) delay(1000);
  }
  // Dinleyiciyi cekirdek 0'a sabitle; yuksek oncelik: ses okuma hic aksamasin.
  xTaskCreatePinnedToCore(dinleyici, "dinleyici", 4096, NULL, 10, NULL, 0);

  while (yazilan < W) delay(10);   // ilk tam pencere dolsun
  hedef = W;
  baslangicMs = millis();
  baslangicOrnek = yazilan;
  kr_sifirla(&karar);
  Serial.println("Dinleniyor...");
}

void loop() {
  // Serial Monitor'den gelen etiket varsa ayirici satir bas
  if (Serial.available()) {
    String e = Serial.readStringUntil('\n');
    e.trim();
    if (e.length()) Serial.printf("----- %s -----\n", e.c_str());
  }

  // 1) Bir sonraki pencerenin sesi gelene kadar bekle
  uint32_t t0 = millis();
  while (yazilan < hedef) delay(1);
  uint32_t beklemeMs = millis() - t0;

  // Model cok geride kaldiysa (halkadaki veri ustune yazilmissa) en guncel pencereye atla
  uint32_t simdi = yazilan;
  if (simdi - hedef > HALKA - W) {
    atlanan++;
    hedef = simdi;
  }

  // 2) Halkadaki son 1 sn'yi kopyala (dinleyici bu sirada yazmaya devam eder)
  uint32_t bas = hedef - W;
  int32_t tepe = 0;
  for (uint32_t i = 0; i < W; i++) {
    pencere[i] = halka[(bas + i) % HALKA];
    int32_t a = abs((int32_t)pencere[i]);
    if (a > tepe) tepe = a;
  }

  // 3) Siniflandir
  signal_t sinyal;
  sinyal.total_length = W;
  sinyal.get_data = &sesVerisiniVer;
  ei_impulse_result_t sonuc = { 0 };
  EI_IMPULSE_ERROR r = run_classifier(&sinyal, &sonuc, false);
  if (r != EI_IMPULSE_OK) {
    ei_printf("HATA: run_classifier (%d)\n", r);
    return;
  }
  pencereNo++;
  hedef += ADIM;

  // 4) Akis kontrolu: gecen surede gelmesi gereken ornek sayisina gore gelen (% 100 olmali)
  uint32_t gecenMs = millis() - baslangicMs;
  float akis = gecenMs ? 100.0f * (yazilan - baslangicOrnek) / (gecenMs * (FS / 1000.0f)) : 100.0f;

  float dbfs = 20.0f * log10f((tepe > 0 ? tepe : 1) / 32767.0f);
  size_t enIyi = 0;
  for (size_t i = 1; i < EI_CLASSIFIER_LABEL_COUNT; i++)
    if (sonuc.classification[i].value > sonuc.classification[enIyi].value) enIyi = i;

  ei_printf("#%lu | tepe ", (unsigned long)pencereNo);
  ei_printf_float(dbfs);
  ei_printf(" dBFS | DSP %d, NN %d ms | bekleme %lu ms | akis %% ",
            sonuc.timing.dsp, sonuc.timing.classification, (unsigned long)beklemeMs);
  ei_printf_float(akis);
  ei_printf(" | atlanan %lu |", (unsigned long)atlanan);
  for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; i++) {
    ei_printf(" %s%s ", (i == enIyi ? "*" : ""), sonuc.classification[i].label);
    ei_printf_float(sonuc.classification[i].value);
  }
  ei_printf("\n");

  // 5) Karar katmani: sinif indekslerini bir kez etiket adindan bul (model degisirse sira kaymasin)
  if (iAlarm < 0) {
    for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; i++) {
      const char *ad = sonuc.classification[i].label;
      if (!strcmp(ad, "alarm")) iAlarm = i;
      else if (!strcmp(ad, "kapi_zili")) iZil = i;
      else if (!strcmp(ad, "kapi_calma")) iKapi = i;
    }
    if (iAlarm < 0 || iZil < 0 || iKapi < 0) {
      Serial.println("HATA: modelde alarm / kapi_zili / kapi_calma etiketleri bulunamadi");
      while (true) delay(1000);
    }
  }
  uint8_t oncekiEtiket = karar.etiket, oncekiYuk = karar.yukseltildi;
  uint8_t olay = kr_adim(&karar, sonuc.classification[iAlarm].value,
                         sonuc.classification[iZil].value, sonuc.classification[iKapi].value);
  uint32_t no = karar.n - 1;   // bu pencerenin numarasi (0'dan)
  if (olay & KR_OLAY_TON_BITTI)
    Serial.printf(">>> BITTI: %s (%.1f sn)\n", oncekiYuk ? "ALARM!" : tonAdi(oncekiEtiket),
                  (no - karar.tonBas) * KR_ADIM_MS / 1000.0f);
  if (olay & KR_OLAY_KAPI_BITTI)
    Serial.printf(">>> BITTI: KAPI (%.1f sn)\n", (no - karar.kapiBas) * KR_ADIM_MS / 1000.0f);
  if (olay & KR_OLAY_TON_BASLADI) Serial.printf(">>> UYARI: %s\n", tonAdi(karar.etiket));
  if (olay & KR_OLAY_YUKSELDI)    Serial.println(">>> ALARM!");
  if (olay & KR_OLAY_KAPI_BASLADI) Serial.println(">>> UYARI: KAPI");
}
