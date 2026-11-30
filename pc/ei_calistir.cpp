// ei_calistir: kartla AYNI int8 modeli bilgisayarda bir WAV uzerinde calistirir.
// Kullanim: ei_calistir <dosya.wav> [--hpf <Hz>]   (varsayilan HPF_HZ = kartla ayni, hpf.h; --hpf 0 = suzgecsiz)
// WAV: 16 kHz, mono, 16 bit (kaydet.py / hazirla.py ciktisi). Pencere 1 sn, kaydirma 0,5 sn (kartla ayni).
// Cikti: cihaz.ino'nun seri log bicimi -> python/karar_dogrula.py --log ile okunur.
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <vector>
#include "edge-impulse-sdk/classifier/ei_run_classifier.h"

static std::vector<float> pencere;
static int veri_ver(size_t off, size_t len, float *out) { memcpy(out, &pencere[off], len * sizeof(float)); return 0; }

static bool wav_oku(const char *yol, std::vector<int16_t> &x, int &sr) {
  FILE *f = fopen(yol, "rb"); if (!f) return false;
  char id[4]; uint32_t boy; uint16_t fmt = 0, kanal = 0, bit = 0; sr = 0;
  fread(id, 1, 4, f); fread(&boy, 4, 1, f); fread(id, 1, 4, f);
  while (fread(id, 1, 4, f) == 4 && fread(&boy, 4, 1, f) == 1) {
    if (!memcmp(id, "fmt ", 4)) { long p = ftell(f); fread(&fmt, 2, 1, f); fread(&kanal, 2, 1, f); fread(&sr, 4, 1, f);
      fseek(f, p + 14, SEEK_SET); fread(&bit, 2, 1, f); fseek(f, p + boy, SEEK_SET); }
    else if (!memcmp(id, "data", 4)) { x.resize(boy / 2); fread(x.data(), 2, x.size(), f); break; }
    else fseek(f, boy + (boy & 1), SEEK_CUR);
  }
  fclose(f);
  return fmt == 1 && kanal == 1 && bit == 16 && !x.empty();
}

// Yuksek geciren suzgec: kartla AYNI dosya (esp/cihaz/hpf.h; Makefile -I../esp/cihaz)
#include "hpf.h"

int main(int argc, char **argv) {
  if (argc < 2) { fprintf(stderr, "kullanim: %s dosya.wav [--hpf Hz]  (varsayilan %.0f = kartla ayni, 0 = kapali)\n", argv[0], HPF_HZ); return 1; }
  float hpf = HPF_HZ;   // varsayilan kartla ayni (hpf.h); unutulursa sessizce suzgecsiz calismasin
  for (int i = 2; i + 1 < argc; i++) if (!strcmp(argv[i], "--hpf")) hpf = atof(argv[i + 1]);
  std::vector<int16_t> ham; int sr;
  if (!wav_oku(argv[1], ham, sr) || sr != EI_CLASSIFIER_FREQUENCY) { fprintf(stderr, "WAV okunamadi ya da 16 kHz/mono/16 bit degil: %s\n", argv[1]); return 1; }
  if (hpf > 0) { hpf_t f; hpf_kur(&f, hpf, (float)sr); for (auto &v : ham) v = hpf_ornek(&f, v); }   // kartla ayni: int16 -> suzgec -> kirp -> int16
  std::vector<float> x(ham.begin(), ham.end());
  const size_t W = EI_CLASSIFIER_RAW_SAMPLE_COUNT, S = W / 2;
  printf("=== ei_calistir: %s | hpf %.0f Hz | %d sinif ===\n", argv[1], hpf, EI_CLASSIFIER_LABEL_COUNT);
  if (x.size() < W) x.resize(W, 0.0f);                    // kisa parca: sona sessizlik (Studio zero-pad gibi)
  pencere.resize(W);
  unsigned no = 0;
  for (size_t b = 0; b + W <= x.size(); b += S) {
    float tepe = 0;
    for (size_t i = 0; i < W; i++) { pencere[i] = x[b + i]; float a = fabsf(pencere[i]); if (a > tepe) tepe = a; }
    signal_t s; s.total_length = W; s.get_data = &veri_ver;
    ei_impulse_result_t r = { 0 };
    if (run_classifier(&s, &r, false) != EI_IMPULSE_OK) { fprintf(stderr, "run_classifier hatasi\n"); return 1; }
    size_t en = 0; for (size_t i = 1; i < EI_CLASSIFIER_LABEL_COUNT; i++) if (r.classification[i].value > r.classification[en].value) en = i;
    printf("#%u | tepe %f dBFS | DSP %d, NN %d ms |", ++no, 20 * log10f((tepe > 0 ? tepe : 1) / 32767.0f), r.timing.dsp, r.timing.classification);
    for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; i++) printf(" %s%s %f", i == en ? "*" : "", r.classification[i].label, r.classification[i].value);
    printf("\n");
  }
  return 0;
}
