// Faz 4 zemin testi: kayit_akisi ile AYNI ses akisi + istege bagli OLED ve titresim motoru.
// Amac: OLED ve motor baglanip calisirken mikrofona gurultu/titresim geciyor mu? (Dokuman Bolum 6)
// Kayit: python kaydet.py <ad> 30 faz4_zemin  ->  olcum: python zemin.py <kayit.wav>
// Ses zinciri kayit_akisi.ino ile birebir ayni (GAIN, DC engelleyici, paket isareti); degistirme.

// ===== DENEME SECIMI (her kayittan once ayarla) =====
#define OLED_VAR  1   // 1: OLED baslatilir, ekranda yazi durur (yazi acilista bir kez yazilir, kayit sirasinda I2C trafigi yok)
#define MOTOR_VAR 1   // 1: motor 5 sn kapali / 5 sn acik doner (ilk 5 sn kapali)
#define EKRAN_MODU 1  // (OLED_VAR 1 iken) 0: ekran KAPALI (yazi yazilir, sonra kapatma komutu; tarama durur)
                      //                   1: normal parlaklik   2: KISIK (en dusuk parlaklik, dim)
// =====================================================

#define GAIN 0.1      // kayit_akisi ile AYNI (SABIT)

#include <ESP_I2S.h>
I2SClass I2S;
#define I2S_SCK 5
#define I2S_WS  6
#define I2S_SD  7

#define OLED_SDA 8
#define OLED_SCL 9
#define MOTOR_PIN 21   // 4 Aralik 2026: 4 -> 21 (motor alt pin sirasina, mikrofondan uzaga; 19/20 USB hatti oldugu icin 21)
#define MOTOR_PERIYOT_MS 5000

#if OLED_VAR
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
Adafruit_SSD1306 ekran(128, 64, &Wire, -1);
#endif

#define BLOK 512
#define ACILIS_ATLA (16000 * 3 / 2)
#define DC_A 0.995f

const uint8_t SYNC[2] = {0xAA, 0x55};

float dc_x1 = 0.0f, dc_y1 = 0.0f;
float dcEngelle(int32_t x) {
  float y = (float)x - dc_x1 + DC_A * dc_y1;
  dc_x1 = (float)x;
  dc_y1 = y;
  return y;
}

unsigned long baslangic = 0;

void setup() {
  // Motor pini en basta LOW: acilista motor kendiliginden donmesin.
  pinMode(MOTOR_PIN, OUTPUT);
  digitalWrite(MOTOR_PIN, LOW);

#if OLED_VAR
  Wire.begin(OLED_SDA, OLED_SCL);
  if (ekran.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    ekran.clearDisplay();
    ekran.setTextColor(SSD1306_WHITE);
    ekran.setTextSize(2);
    ekran.setCursor(0, 0);
    ekran.println("ZEMIN");
    ekran.println("TESTI");
    ekran.setTextSize(1);
    ekran.println(MOTOR_VAR ? "motor: 5 sn / 5 sn" : "motor: yok");
    ekran.println(EKRAN_MODU == 0 ? "ekran: kapali" : (EKRAN_MODU == 2 ? "ekran: kisik" : "ekran: normal"));
    ekran.display();
#if EKRAN_MODU == 2
    ekran.dim(true);                              // parlaklik en dusuk
#elif EKRAN_MODU == 0
    delay(1000);                                  // yaziyi 1 sn goster (calistigini gormek icin)
    ekran.ssd1306_command(SSD1306_DISPLAYOFF);    // ekran kapali: tarama ve gerilim yukseltici durur
#endif
  }
  // OLED bulunamazsa ses akisi yine baslar (kayit bozulmasin); ekranin bos kalmasi hatayi gosterir.
#endif

  Serial.begin(460800);
  I2S.setPins(I2S_SCK, I2S_WS, -1, I2S_SD);
  I2S.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
  for (long i = 0; i < ACILIS_ATLA; i++) {
    int32_t raw = I2S.read();
    dcEngelle(raw >> 11);
  }
  baslangic = millis();
}

void loop() {
#if MOTOR_VAR
  // 0-5 sn kapali, 5-10 sn acik, 10-15 kapali ... (akis basindan itibaren)
  bool acik = ((millis() - baslangic) / MOTOR_PERIYOT_MS) % 2 == 1;
  digitalWrite(MOTOR_PIN, acik ? HIGH : LOW);
#endif

  int16_t out[BLOK];
  for (int i = 0; i < BLOK; i++) {
    int32_t raw = I2S.read();
    float y = dcEngelle(raw >> 11);
    int32_t v = (int32_t)(y * GAIN);
    if (v > 32767) v = 32767;
    if (v < -32768) v = -32768;
    out[i] = (int16_t)v;
  }
  Serial.write(SYNC, 2);
  Serial.write((uint8_t*)out, sizeof(out));
}
