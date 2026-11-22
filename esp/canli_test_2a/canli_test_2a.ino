// Faz 0 / Adim 2a: mikrofon -> kendi kayit zincirimiz -> Edge Impulse siniflandirma (SIRAYLA)
// Dongu: 1 sn kaydet -> siniflandir -> sonucu yaz -> tekrar.
// Siniflandirma surerken gelen ses KACAR (2a icin kabul; 2b'de surekli dinleme).
// Kayit zinciri kayit_akisi.ino ile BIREBIR AYNI olmali (egitim = kullanim kosulu):
//   raw >> 11  ->  DC engelleyici  ->  x GAIN  ->  +-32767 kirp
// Serial Monitor: 115200 baud.

#include <Audio_Classification_-_Keyword_Spotting_inferencing.h>
#include <ESP_I2S.h>

I2SClass I2S;
#define I2S_SCK 5
#define I2S_WS  6
#define I2S_SD  7

#define GAIN 0.1f                    // kayit_akisi ile AYNI (net x3.2)
#define DC_A 0.995f                  // DC engelleyici katsayisi (~12.7 Hz)
#define ACILIS_ATLA (16000 * 3 / 2)  // acilista atilan ornek: 1.5 sn

#define N EI_CLASSIFIER_RAW_SAMPLE_COUNT   // modelin penceresi: 16000 ornek = 1 sn
static int16_t ses[N];                     // 16000 x 2 byte = ~32 KB (dahili SRAM)

// --- kayit zinciri (kayit_akisi ile ayni) ---
float dc_x1 = 0.0f, dc_y1 = 0.0f;
float dcEngelle(int32_t x) {
  float y = (float)x - dc_x1 + DC_A * dc_y1;
  dc_x1 = (float)x;
  dc_y1 = y;
  return y;
}

int16_t ornekOku() {
  int32_t raw = I2S.read();                 // 32-bit ham ornek
  float y = dcEngelle(raw >> 11);           // hizala (x32) + DC'yi cikar
  int32_t v = (int32_t)(y * GAIN);          // kazanc (DC'den SONRA, kirpmadan ONCE)
  if (v > 32767) v = 32767;
  if (v < -32768) v = -32768;
  return (int16_t)v;
}

// Edge Impulse sesi bu fonksiyon araciligiyla parca parca ister.
// int16 degerleri oldugu gibi float'a cevrilir (olceklenmez) — Studio'daki ham veriyle ayni bicim.
static int sesVerisiniVer(size_t offset, size_t length, float *out_ptr) {
  numpy::int16_to_float(&ses[offset], out_ptr, length);
  return 0;
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println();
  Serial.println("=== Adim 2a: mikrofon -> Edge Impulse (sirayla) ===");
  ei_printf("Pencere: %d ornek, %d Hz, %d sinif\n",
            EI_CLASSIFIER_RAW_SAMPLE_COUNT, EI_CLASSIFIER_FREQUENCY, EI_CLASSIFIER_LABEL_COUNT);

  I2S.setPins(I2S_SCK, I2S_WS, -1, I2S_SD);
  if (!I2S.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO)) {
    Serial.println("HATA: I2S baslatilamadi");
    while (true) delay(1000);
  }
  // Acilis kaymasi: bu ornekler kullanilmaz ama DC engelleyici yerlessin diye okunur.
  for (long i = 0; i < ACILIS_ATLA; i++) ornekOku();
  Serial.println("Dinleniyor...");
}

void loop() {
  // 1) 1 sn kaydet
  uint32_t t0 = millis();
  int32_t tepe = 0;
  for (int i = 0; i < N; i++) {
    ses[i] = ornekOku();
    int32_t a = abs((int32_t)ses[i]);
    if (a > tepe) tepe = a;
  }
  uint32_t kayitMs = millis() - t0;

  // 2) siniflandir
  signal_t sinyal;
  sinyal.total_length = N;
  sinyal.get_data = &sesVerisiniVer;
  ei_impulse_result_t sonuc = { 0 };
  EI_IMPULSE_ERROR r = run_classifier(&sinyal, &sonuc, false);
  if (r != EI_IMPULSE_OK) {
    ei_printf("HATA: run_classifier (%d)\n", r);
    return;
  }

  // 3) yaz: kayit suresi | tepe seviye | sureler | olasiliklar  (en yuksegin yaninda *)
  float dbfs = 20.0f * log10f((tepe > 0 ? tepe : 1) / 32767.0f);
  size_t enIyi = 0;
  for (size_t i = 1; i < EI_CLASSIFIER_LABEL_COUNT; i++)
    if (sonuc.classification[i].value > sonuc.classification[enIyi].value) enIyi = i;

  ei_printf("kayit %lu ms | tepe ", (unsigned long)kayitMs);
  ei_printf_float(dbfs);
  ei_printf(" dBFS | DSP %d ms, NN %d ms |", sonuc.timing.dsp, sonuc.timing.classification);
  for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; i++) {
    ei_printf(" %s%s ", (i == enIyi ? "*" : ""), sonuc.classification[i].label);
    ei_printf_float(sonuc.classification[i].value);
  }
  ei_printf("\n");
}
