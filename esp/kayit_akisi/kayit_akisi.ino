// INMP441 -> ESP32-S3 -> Serial ham ses akisi (kaydet.py ile kullanilir)
// Zincir: raw >> 11  ->  DC engelleyici  ->  x GAIN  ->  +-32767 kirp  ->  [0xAA 0x55] + 512 ornek
// (Isaretsiz eski surum: git gecmisindeki ilk commit)

// ===== AYARLANACAK DEGER =====
#define GAIN 0.1      // KESIN (20 Kasim 2026): >>11 (x32) ile net x3.2. Alkis/yuksek seste kirpmamak icin secildi.
                      // DEGISIRSE butun egitim verisi yeniden kaydedilmeli. Sessiz sesler icin Studio'da noise floor ayarlanir.
// =============================

#include <ESP_I2S.h>
I2SClass I2S;
#define I2S_SCK 5
#define I2S_WS  6
#define I2S_SD  7

#define BLOK 512                     // paket basina ornek sayisi (kaydet.py'deki BLOK ile AYNI)
#define ACILIS_ATLA (16000 * 3 / 2)  // acilista atilan ornek: 1.5 sn
#define DC_A 0.995f                  // DC engelleyici katsayisi -> kesim ~12.7 Hz

const uint8_t SYNC[2] = {0xAA, 0x55};   // paket baslangic isareti (kaydet.py ile AYNI)

// DC engelleyici (birinci dereceden yuksek geciren): y[n] = x[n] - x[n-1] + a*y[n-1]
// Sinyalin yavas degisen ortalamasini (DC kaymasi) cikarir; sesin kendisine dokunmaz.
float dc_x1 = 0.0f, dc_y1 = 0.0f;
float dcEngelle(int32_t x) {
  float y = (float)x - dc_x1 + DC_A * dc_y1;
  dc_x1 = (float)x;
  dc_y1 = y;
  return y;
}

void setup() {
  Serial.begin(460800);   // kaydet.py'deki BAUD ile AYNI olmali
  I2S.setPins(I2S_SCK, I2S_WS, -1, I2S_SD);
  I2S.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
  // Acilista mikrofon cikisi kararsiz. Bu ornekler gonderilmez,
  // ama DC engelleyiciden gecirilir ki filtre de yerlesmis olarak baslasin.
  for (long i = 0; i < ACILIS_ATLA; i++) {
    int32_t raw = I2S.read();
    dcEngelle(raw >> 11);
  }
}

void loop() {
  int16_t out[BLOK];
  for (int i = 0; i < BLOK; i++) {
    int32_t raw = I2S.read();               // 32-bit ham ornek
    float y = dcEngelle(raw >> 11);         // hizala (x32) + DC'yi cikar
    int32_t v = (int32_t)(y * GAIN);        // kazanc (DC'den SONRA, kirpmadan ONCE)
    if (v > 32767) v = 32767;               // tasmayi kirp
    if (v < -32768) v = -32768;
    out[i] = (int16_t)v;
  }
  Serial.write(SYNC, 2);                       // once isaret
  Serial.write((uint8_t*)out, sizeof(out));    // sonra 512 ornek (1024 byte)
}
