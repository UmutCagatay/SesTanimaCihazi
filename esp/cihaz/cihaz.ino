// Faz 2 cihaz yazilimi (canli_test_2b iskeletinden)
// Model: SesTanima-Model3b, impulse 9 (Model3b-v52-tohum22, 1 sn), int8 (Faz 7; once Model2 impulse 1)
// Adim 2: karar kurali (karar.h) -> seri ciktida ">>> UYARI / ALARM! / BITTI" satirlari
// v2.13: kayit zincirinden sonra yuksek geciren suzgec (hpf.h; v2.17: 30 Hz, once 100 Hz)
// v2.24 (Faz 4): uyari cikislari - titresim motoru (GPIO21) + OLED (SDA 8 / SCL 9)
//   EKRAN VE TITRESIM YALNIZ UYARI ANINDA: sessizken ekran kapali (taramasi mikrofona ~84 Hz
//   katlarinda cizirti katiyor; Dokuman Bolum 5-6). Uyari: surekli titresim + sesin adi;
//   ALARM!'a yukselince kesik titresim (0,3 sn acik / 0,2 sn kapali). Ton ve kapi ayni anda: ton gosterilir.
//   Motor ayri bir gorevde (ana dongu her pencerede ~0,2 sn modeli bekliyor; desen aksamasin).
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
// Serial Monitor: 115200 baud, satir sonu "Newline". Ust kutuya yazilan komutlar:
//   cikis kapali / cikis acik : ekran + motoru kapatir / acar (karar ve log aynen surer; dongu testi icin)
//   ekran dene                : ekrana 3 sn "ALARM!" yazar (motorsuz; ekran calisiyor mu denemesi)
// (Kontrast denendi: bu panelde 1-207 arasi gorunur fark yok, 0 = sonuk -> kutuphanenin varsayilani kullanilir.)
//   baska bir sey             : ciktiya ayirici etiket satiri ("----- ... -----")

#include <SesTanima-Model3b_inferencing.h>
#include <ESP_I2S.h>
#include <Wire.h>
#include <Adafruit_GFX.h>       // Adafruit GFX 2.0.0
#include <Adafruit_SSD1306.h>   // Adafruit SSD1306 2.5.18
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

// --- Uyari cikislari (Faz 4, Dokuman v2.24) ---
#define OLED_SDA  8
#define OLED_SCL  9
#define MOTOR_PIN 21               // 4 Aralik 2026: 4 -> 21 (19/20 USB hatti)
#define KESIK_ACIK_MS   300        // ALARM! titresim deseni
#define KESIK_KAPALI_MS 200
#define EKRAN_DENE_MS   3000

Adafruit_SSD1306 ekran(128, 64, &Wire, -1);
bool ekranVar = false;             // OLED bulunamazsa cihaz yine calisir (yalniz titresim)
bool cikisAcik = true;             // "cikis kapali" / "cikis acik"
uint32_t ekranDeneBitis = 0;       // "ekran dene" suresi (millis)
volatile uint8_t motorMod = 0;     // 0 kapali, 1 surekli, 2 kesik (ALARM!)

enum { G_YOK = 0, G_ZIL, G_ALARM, G_YUKSELDI, G_KAPI };
uint8_t gosterilen = G_YOK;

// Motor gorevi: motorMod'a gore pini surer (10 ms'de bir bakar)
void motorGorevi(void *arg) {
  uint8_t onceki = 0;
  uint32_t t0 = 0;
  while (true) {
    uint8_t m = motorMod;
    if (m != onceki) { onceki = m; t0 = millis(); }   // desen her degisimde bastan (once acik)
    bool acik = (m == 1) ||
                (m == 2 && ((millis() - t0) % (KESIK_ACIK_MS + KESIK_KAPALI_MS)) < KESIK_ACIK_MS);
    digitalWrite(MOTOR_PIN, acik ? HIGH : LOW);
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

static void ortaliYaz(const char *s, int y) {   // yazi boyu 3: harf 18 x 24 piksel
  int x = (128 - (int)strlen(s) * 18) / 2;
  ekran.setCursor(x < 0 ? 0 : x, y);
  ekran.print(s);
}

// Ekrani g durumuna getirir. G_YOK: temizle + KAPAT (tarama durur, cizirti yok).
void ekranYaz(uint8_t g) {
  if (!ekranVar) return;
  if (g == G_YOK) {
    ekran.clearDisplay();
    ekran.display();
    ekran.ssd1306_command(SSD1306_DISPLAYOFF);
    return;
  }
  ekran.clearDisplay();
  ekran.setTextSize(3);
  ekran.setTextColor(SSD1306_WHITE);
  if (g == G_ZIL)            { ortaliYaz("KAPI", 4); ortaliYaz("ZILI", 36); }
  else if (g == G_ALARM)     ortaliYaz("ALARM", 20);
  else if (g == G_YUKSELDI)  ortaliYaz("ALARM!", 20);
  else                       ortaliYaz("KAPI", 20);
  ekran.display();                              // once icerik, sonra ac (eski icerik gorunmesin)
  ekran.ssd1306_command(SSD1306_DISPLAYON);
}

// Karar durumuna gore ekran + motor (her pencereden sonra ve komutlardan sonra cagrilir)
void cikislariGuncelle() {
  uint8_t g = G_YOK, m = 0;
  if (cikisAcik) {
    if (karar.tonAktif) {                        // oncelik ton (Dokuman Bolum 5)
      g = karar.yukseltildi ? G_YUKSELDI : (karar.etiket == KR_ETIKET_ALARM ? G_ALARM : G_ZIL);
      m = karar.yukseltildi ? 2 : 1;
    } else if (karar.kapiAktif) {
      g = G_KAPI;
      m = 1;
    }
  }
  if (g == G_YOK && (int32_t)(ekranDeneBitis - millis()) > 0) g = G_YUKSELDI;   // "ekran dene" (motorsuz)
  motorMod = m;
  if (g != gosterilen) { ekranYaz(g); gosterilen = g; }
}

void setup() {
  // Motor pini en basta LOW: acilista motor kendiliginden donmesin.
  pinMode(MOTOR_PIN, OUTPUT);
  digitalWrite(MOTOR_PIN, LOW);

  Serial.begin(115200);
  delay(500);
  Serial.println();
  Serial.println("=== Faz 7 / cihaz: Model3b tohum 22, W = 1 sn, S = 0.5 sn, titresim + OLED ===");

  // OLED: acilista 1 sn "HAZIR", sonra kapali (yalniz uyari aninda acilir)
  Wire.begin(OLED_SDA, OLED_SCL);
  ekranVar = ekran.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  if (ekranVar) {
    ekran.clearDisplay();
    ekran.setTextSize(3);
    ekran.setTextColor(SSD1306_WHITE);
    ortaliYaz("HAZIR", 20);
    ekran.display();
    delay(1000);
    ekranYaz(G_YOK);
    Serial.println("OLED: tamam (sessizken kapali)");
  } else {
    Serial.println("UYARI: OLED bulunamadi - yalniz titresim");
  }
  xTaskCreatePinnedToCore(motorGorevi, "motor", 2048, NULL, 2, NULL, 1);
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
    if (e == "cikis kapali" || e == "cikis acik") {
      cikisAcik = (e == "cikis acik");
      Serial.printf(">>> CIKIS: %s\n", cikisAcik ? "acik" : "kapali");
      cikislariGuncelle();
    } else if (e == "ekran dene") {
      ekranDeneBitis = millis() + EKRAN_DENE_MS;
      Serial.printf(">>> EKRAN DENE: %d sn\n", EKRAN_DENE_MS / 1000);
      cikislariGuncelle();
    } else if (e.length()) {
      Serial.printf("----- %s -----\n", e.c_str());
    }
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

  // 6) Uyari cikislari: ekran + titresim yalniz uyari aninda
  cikislariGuncelle();
}
