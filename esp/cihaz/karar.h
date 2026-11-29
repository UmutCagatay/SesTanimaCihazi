// karar.h - Karar katmani (Proje Dokumani v2.12, Bolum 5: parametreler v1 + bitis kurali + yukseltme v2)
//
// Her 0,5 sn'de bir pencere sonucu verilir (kr_adim); fonksiyon o pencerede olan
// olaylari (bit) dondurur. Arduino'ya bagli degil: kartta cihaz.ino, bilgisayarda
// test/karar_test.c ayni dosyayi kullanir (dogrulama: python/karar_dogrula.py).
//
// Kurallar (python/karar_simulasyonu.py ile ayni):
//   tonlu pencere  : p_alarm + p_zil >= ESIK
//   algilama       : son 3 pencerenin en az 2'si tonlu  -> TON uyarisi baslar
//                    etiket: o 3 pencerede alarm toplami > zil toplami ise ALARM, degilse KAPI ZILI
//   suruyor        : son 8 pencerenin (4 sn) en az 4'u tonlu (8 pencere dolmus olmali)
//   yukseltme (v2) : suruyor art arda 14 pencere VE algilama su an dogru -> "ALARM!"
//                    14 = 8 sn (16 pencere) - (blogun algilamaya gore gecikmesi: 4 - 2 tonlu pencere)
//                    "su an dogru": ses bittikten sonra blogun ~4 sn daha dogru kalmasi yukseltmeye sayilmaz
//                    (v1'de 9 ardisik blok + bu uzama ~4 sn'lik sesi ALARM'a ceviriyordu; Gunluk 07)
//   kapi uyarisi   : son 3 pencerenin en az 2'sinde p_kapi >= ESIK; yukseltme yok
// Bitis (v2.11):
//   TON   : algilama VE suruyor ikisi birden bozulunca (T3'un 1,5 sn sessizligini kopruler)
//   ALARM!: suruyor bozulunca (uyari biter)
//   KAPI  : algilama bozulunca
#ifndef KARAR_H
#define KARAR_H

#include <stdint.h>
#include <string.h>

#define KR_ESIK         0.5f
#define KR_N_ALGI       3
#define KR_K_ALGI       2
#define KR_N_BLOK       8
#define KR_K_BLOK       4
#define KR_ADIM_MS      500
#define KR_T_YUKSELT_MS 8000
// 8 sn = 16 pencere; blok, algilamadan (K_BLOK - K_ALGI) = 2 pencere sonra dogru olur -> 14
#define KR_YUKSELT_PEN  (KR_T_YUKSELT_MS / KR_ADIM_MS - (KR_K_BLOK - KR_K_ALGI))

#define KR_ETIKET_ZIL   1
#define KR_ETIKET_ALARM 2

// kr_adim donus degeri: o pencerede olan olaylar (birden fazla bit olabilir)
#define KR_OLAY_TON_BASLADI  0x01
#define KR_OLAY_YUKSELDI     0x02
#define KR_OLAY_TON_BITTI    0x04
#define KR_OLAY_KAPI_BASLADI 0x08
#define KR_OLAY_KAPI_BITTI   0x10

typedef struct {
  uint32_t n;                     // islenen pencere sayisi
  uint8_t  ton[KR_N_BLOK];        // son 8 pencere tonlu mu (halka, yer = no % 8)
  uint8_t  kapi[KR_N_ALGI];       // son 3 pencere kapi >= esik mi (halka, yer = no % 3)
  float    a[KR_N_ALGI], z[KR_N_ALGI];  // son 3 pencerenin alarm / zil olasiligi
  uint16_t blokArdisik;           // "suruyor" art arda kac pencere saglandi
  uint8_t  tonAktif, yukseltildi, etiket, kapiAktif;
  uint32_t tonBas, kapiBas;       // uyarinin basladigi pencere (0'dan sayilir)
} karar_t;

static inline void kr_sifirla(karar_t *k) { memset(k, 0, sizeof(*k)); }

static inline uint8_t kr_adim(karar_t *k, float pAlarm, float pZil, float pKapi) {
  uint8_t olay = 0;
  uint32_t no = k->n;                       // bu pencerenin numarasi
  k->ton[no % KR_N_BLOK]  = (pAlarm + pZil) >= KR_ESIK;
  k->kapi[no % KR_N_ALGI] = pKapi >= KR_ESIK;
  k->a[no % KR_N_ALGI] = pAlarm;
  k->z[no % KR_N_ALGI] = pZil;
  k->n = no + 1;

  // son 3 pencere (acilista daha az: yazilmamis yerler 0 -> sayilmaz)
  uint32_t m3 = k->n < KR_N_ALGI ? k->n : KR_N_ALGI;
  int ton3 = 0, kapi3 = 0;
  float sa = 0, sz = 0;
  for (uint32_t i = 0; i < m3; i++) {
    uint32_t p = no - i;
    ton3  += k->ton[p % KR_N_BLOK];
    kapi3 += k->kapi[p % KR_N_ALGI];
    sa += k->a[p % KR_N_ALGI];
    sz += k->z[p % KR_N_ALGI];
  }
  // son 8 pencere ("suruyor" icin 8'i de dolmus olmali)
  int ton8 = 0;
  for (int i = 0; i < KR_N_BLOK; i++) ton8 += k->ton[i];
  uint8_t algi = ton3 >= KR_K_ALGI;
  uint8_t blok = (k->n >= KR_N_BLOK) && (ton8 >= KR_K_BLOK);
  if (blok) { if (k->blokArdisik < 0xFFFF) k->blokArdisik++; }
  else k->blokArdisik = 0;

  // --- TON uyarisi (zil / alarm) ---
  if (!k->tonAktif) {
    if (algi) {
      k->tonAktif = 1; k->yukseltildi = 0; k->tonBas = no;
      k->etiket = (sa > sz) ? KR_ETIKET_ALARM : KR_ETIKET_ZIL;
      olay |= KR_OLAY_TON_BASLADI;
    }
  } else if ((!algi && !blok) || (k->yukseltildi && !blok)) {
    k->tonAktif = 0; k->yukseltildi = 0;
    olay |= KR_OLAY_TON_BITTI;
  }
  if (k->tonAktif && !k->yukseltildi && algi && k->blokArdisik >= KR_YUKSELT_PEN) {
    k->yukseltildi = 1;
    olay |= KR_OLAY_YUKSELDI;
  }

  // --- KAPI uyarisi ---
  uint8_t kapiAlgi = kapi3 >= KR_K_ALGI;
  if (!k->kapiAktif && kapiAlgi) {
    k->kapiAktif = 1; k->kapiBas = no;
    olay |= KR_OLAY_KAPI_BASLADI;
  } else if (k->kapiAktif && !kapiAlgi) {
    k->kapiAktif = 0;
    olay |= KR_OLAY_KAPI_BITTI;
  }
  return olay;
}

#endif
