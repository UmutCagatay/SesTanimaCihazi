// Yuksek geciren suzgec (Dokuman v2.13, Bolum 12)
// 2. derece Butterworth, RBJ "Audio EQ Cookbook" biquad formulu, Q = 1/sqrt(2).
// Amac: odadaki 0-20 Hz ugultuyu (ruzgar / bina titresimi) modele vermemek.
//
// AYNI DOSYA uc yerde kullanilir (sonuclar birebir ayni olsun diye):
//   esp/cihaz/cihaz.ino   - kartta, kayit zincirinden sonra
//   pc/ei_calistir.cpp    - bilgisayarda --hpf secenegi
//   python/hazirla.py     - ayni katsayi formulu (egitim verisi)
// Arduino'dan bagimsiz, saf C.
#ifndef HPF_H
#define HPF_H
#include <math.h>
#include <stdint.h>

// v2.17 (1 Aralik 2026): 100 -> 30 Hz. 100 Hz gercek kapi vuruslarinin tok kismini da kesiyordu
// (kendi kayitlarimizda 4 vurus serisinden 1'i kaldi); 20-50 Hz uguultuyu ayni olcude atip vuruslari koruyor.
#define HPF_HZ 30.0f

typedef struct { float b0, b1, b2, a1, a2, x1, x2, y1, y2; } hpf_t;

static inline void hpf_kur(hpf_t *f, float fc, float fs) {
  float w = 2.0f * 3.14159265f * fc / fs, c = cosf(w), al = sinf(w) / (2.0f * 0.70710678f), a0 = 1.0f + al;
  f->b0 = (1.0f + c) / 2.0f / a0;  f->b1 = -(1.0f + c) / a0;  f->b2 = f->b0;
  f->a1 = -2.0f * c / a0;          f->a2 = (1.0f - al) / a0;
  f->x1 = f->x2 = f->y1 = f->y2 = 0.0f;
}

static inline float hpf_adim(hpf_t *f, float x) {
  float y = f->b0 * x + f->b1 * f->x1 + f->b2 * f->x2 - f->a1 * f->y1 - f->a2 * f->y2;
  f->x2 = f->x1; f->x1 = x; f->y2 = f->y1; f->y1 = y;
  return y;
}

// int16 ornek -> suzgec -> kesme (int32 donusumu, cihazdaki zincirle ayni) -> +-32767 kirp -> int16
static inline int16_t hpf_ornek(hpf_t *f, int16_t x) {
  int32_t v = (int32_t)hpf_adim(f, (float)x);
  if (v > 32767) v = 32767;
  if (v < -32768) v = -32768;
  return (int16_t)v;
}
#endif
