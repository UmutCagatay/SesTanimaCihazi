// karar_test.c - esp/cihaz/karar.h'yi bilgisayarda calistirir (dogrulama icin).
// Derleme: gcc -O2 -o karar_test test/karar_test.c
// Girdi (stdin), satir satir:
//   R <ad>              yeni kayit: durumu sifirla
//   P <alarm> <zil> <kapi>  bir pencere (0,5 sn)
// Cikti (stdout): her olay icin   O <ad> <pencere_no> <olay_bitleri> <etiket>
//                 her kayit sonunda  S <ad> <pencere_sayisi>
#include <stdio.h>
#include <string.h>
#include "../esp/cihaz/karar.h"

int main(void) {
  char satir[512], ad[256] = "";
  karar_t k; kr_sifirla(&k);
  int acik = 0;
  while (fgets(satir, sizeof satir, stdin)) {
    if (satir[0] == 'R') {
      if (acik) printf("S %s %u\n", ad, (unsigned)k.n);
      sscanf(satir + 2, "%255s", ad);
      kr_sifirla(&k); acik = 1;
    } else if (satir[0] == 'P') {
      float a, z, kp;
      if (sscanf(satir + 2, "%f %f %f", &a, &z, &kp) != 3) continue;
      uint32_t no = k.n;
      uint8_t o = kr_adim(&k, a, z, kp);
      if (o) printf("O %s %u %u %u\n", ad, (unsigned)no, (unsigned)o, (unsigned)k.etiket);
    }
  }
  if (acik) printf("S %s %u\n", ad, (unsigned)k.n);
  return 0;
}
