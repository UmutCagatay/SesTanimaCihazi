#include <ESP_I2S.h>
I2SClass I2S;
#define I2S_SCK 5
#define I2S_WS  6
#define I2S_SD  7

#define GAIN 0.82     // ses hala kisiksa 12-16 yap; cizirti olursa dusur

void setup() {
  Serial.begin(460800);
  I2S.setPins(I2S_SCK, I2S_WS, -1, I2S_SD);
  // 32-bit oku - INMP441'in gercek cozunurlugu
  I2S.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
  delay(500);
}

void loop() {
  int16_t out[512];
  for (int i = 0; i < 512; i++) {
    int32_t raw = I2S.read();     // 32-bit ham ornek
    raw = raw >> 11;              // INMP441'in anlamli bitlerine hizala
    int32_t v = raw * GAIN;       // kazanc uygula
    if (v > 32767) v = 32767;     // tasmayi kirp (cizirtiyi onler)
    if (v < -32768) v = -32768;
    out[i] = (int16_t)v;
  }
  Serial.write((uint8_t*)out, sizeof(out));
}