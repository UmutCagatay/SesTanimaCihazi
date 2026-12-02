import os
import sys
import time
import wave

import serial

PORT = "COM5"     # kendi portun
BAUD = 460800     # ESP koduyla AYNI olmali
SANIYE = 5        # varsayilan sure (sn); ikinci arguman verilirse o kullanilir
RATE = 16000
BLOK = 512        # ESP kodundaki BLOK ile AYNI olmali (paket basina ornek)
SYNC = b"\xAA\x55"  # ESP kodundaki paket baslangic isareti
PAKET = BLOK * 2    # paketteki ses byte'i (16-bit = 2 byte/ornek)

# --- kayit klasoru ---
# Ses kayitlari kisisel veridir ve depoya GIRMEZ: depo klasorunun DISINDA,
# bir ust klasordeki Kayitlar/ altina yazilir. Varsayilan alt klasor: yeni (depo/../Kayitlar/yeni).
# Ucuncu arguman verilirse o alt klasore (yoksa olusturulur), ornek: oturum1_test -> Kayitlar/oturum1_test.
# Script hangi klasorden calistirilirsa calistirilsin yer degismez.
KAYITLAR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Kayitlar"))
alt = sys.argv[3] if len(sys.argv) > 3 else "yeni"
if not alt.replace("_", "").isalnum():
    raise SystemExit("Klasor adi yalniz harf, rakam ve _ olmali, ornek: oturum1_test")
KLASOR = os.path.join(KAYITLAR, alt)
os.makedirs(KLASOR, exist_ok=True)

# --- dosya adi ---
# Etiketli kullanim:  python kaydet.py g02_alkis   -> kayit_g02_alkis.wav
# Etiketsiz kullanim: python kaydet.py             -> kayit_1.wav, kayit_2.wav ...
# Sureli kullanim:    python kaydet.py sarj_takili 30  -> 30 sn kayit (varsayilan 5 sn)
# Klasorlu kullanim:  python kaydet.py test_A1_yakin 758 oturum1_test -> Kayitlar/oturum1_test/kayit_test_A1_yakin.wav
etiket = sys.argv[1] if len(sys.argv) > 1 else ""
if len(sys.argv) > 2:
    try:
        SANIYE = float(sys.argv[2])
    except ValueError:
        raise SystemExit("Sure sayi olmali, ornek: python kaydet.py sarj_takili 30")
    if not 0 < SANIYE <= 1200:
        raise SystemExit("Sure 0-1200 sn arasinda olmali (20 dk).")
if etiket:
    dosya = os.path.join(KLASOR, f"kayit_{etiket}.wav")
    if os.path.exists(dosya):
        raise SystemExit(f"{dosya} zaten var, baska bir etiket ver (eskisinin uzerine yazilmasin).")
else:
    i = 1
    while os.path.exists(os.path.join(KLASOR, f"kayit_{i}.wav")):
        i += 1
    dosya = os.path.join(KLASOR, f"kayit_{i}.wav")

ser = serial.Serial(PORT, BAUD, timeout=1)
# Alma tamponu 1 MB (~30 sn ses). 2 Aralik 2026: 12,6 dk'lik bir kayitta 1 paket (512 ornek = 32 ms) kayboldu.
# Olasi sebep (dogrulanmadi): Windows suruculunun varsayilan tamponu kucuk; laptop bir an yavaslarsa (or. sessiz
# mod) tasar. Buyuk tamponla sonraki kayitlarda kayip gorulmedi.
if hasattr(ser, "set_buffer_size"):
    ser.set_buffer_size(rx_size=1 << 20)
ser.reset_input_buffer()
print(f"KAYIT BASLADI: {SANIYE:g} sn -> {dosya}")
print("Calma listesi kaydiysa SIMDI telefonda CAL'a bas (listenin basinda 10 sn sessizlik var).")
print("Kayit bitene kadar ortami bozma (konusma, tiklama yok - kaydin bir parcasi degilse).")

hedef = int(RATE * SANIYE) * 2
buf = bytearray()
ses = bytearray()
ilk = True        # ilk paketten onceki kirpintilar beklenen bir durum, sayilmaz
atlanan = 0       # akis ortasinda kaybolan byte (0 olmali)
bas = time.time()

while len(ses) < hedef:
    buf += ser.read(4096)
    if ilk and time.time() - bas > 3:
        ser.close()
        raise SystemExit("Isaret bulunamadi. ESP'ye isaretli yeni kodu yukledin mi? BAUD ayni mi?")
    while True:
        k = buf.find(SYNC)
        if k < 0:
            del buf[:-1]          # son byte isaretin ilk yarisi olabilir, tut
            break
        if len(buf) < k + 2 + PAKET + 2:
            break                 # paket + sonraki isaret henuz gelmedi, bekle
        # Dogrulama: paketin hemen arkasinda bir sonraki isaret olmali.
        # (0xAA 0x55 ses verisinin icinde tesadufen de gecebilir; bu kontrol onu eler.)
        if buf[k + 2 + PAKET:k + 4 + PAKET] == SYNC:
            if not ilk:
                atlanan += k
            ilk = False
            ses += buf[k + 2:k + 2 + PAKET]
            del buf[:k + 2 + PAKET]
        else:
            del buf[:k + 1]       # sahte isaret, bir byte ilerle

ser.close()
ses = ses[:hedef]

with wave.open(dosya, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(bytes(ses))

print(f"Bitti -> {dosya} olustu ({len(ses) / 2 / RATE:.1f} sn)")
if atlanan:
    print(f"UYARI: akis ortasinda {atlanan} byte kayboldu (veri kaybi var).")
