import os
import sys
import time
import wave

try:
    import winsound   # Windows'un kendi modulu (ek kurulum yok); --cal icin
except ImportError:
    winsound = None

import serial

PORT = "COM5"     # kendi portun
BAUD = 460800     # ESP koduyla AYNI olmali
SANIYE = 5        # varsayilan sure (sn); ikinci arguman verilirse o kullanilir
RATE = 16000
BLOK = 512        # ESP kodundaki BLOK ile AYNI olmali (paket basina ornek)
SYNC = b"\xAA\x55"  # ESP kodundaki paket baslangic isareti
PAKET = BLOK * 2    # paketteki ses byte'i (16-bit = 2 byte/ornek)

# --- laptoptan calma (5 Aralik 2026, Faz 5 egitim kaydi) ---
# --cal <dosya.wav> verilirse liste LAPTOPUN hoparlorunden calinir: karttan ilk ses paketi geldigi an baslar
# (kullanici laptopa dokunmaz, "8 sn icinde bas" adimi yok). Listenin basinda 10 sn sessizlik + isaret sesi
# oldugu icin etiketle.py kaymayi yine isaretten bulur. Verilmezse eski yol: telefonda el ile CAL.
# Ornek: python python\kayit\kaydet.py B1_egitim_yakin 900 egitim --cal ..\Kayitlar\calma_listeleri\egitim\liste_egitim_yakin.wav
CAL = None
if "--cal" in sys.argv:
    i = sys.argv.index("--cal")
    if i + 1 >= len(sys.argv):
        raise SystemExit("--cal'dan sonra calinacak wav dosyasi yazilmali.")
    CAL = os.path.abspath(sys.argv[i + 1])
    del sys.argv[i:i + 2]
    if winsound is None:
        raise SystemExit("--cal yalniz Windows'ta calisir (winsound).")
    if not os.path.isfile(CAL):
        raise SystemExit(f"Calinacak dosya yok: {CAL}")
    with wave.open(CAL, "rb") as w:
        CAL_SN = w.getnframes() / w.getframerate()

# --- bekleme (5 Aralik 2026): --bekle SN -> Enter'dan SN sn sonra kayit (ve --cal ile laptop listesi) baslar;
# kullanici Enter'a basip odadan cikabilir. Cikarken cikan sesler kayda girmez.
BEKLE = 0.0
if "--bekle" in sys.argv:
    i = sys.argv.index("--bekle")
    try:
        BEKLE = float(sys.argv[i + 1])
    except (IndexError, ValueError):
        raise SystemExit("--bekle'den sonra saniye yazilmali, ornek: --bekle 60")
    del sys.argv[i:i + 2]
    if not 0 <= BEKLE <= 600:
        raise SystemExit("--bekle 0-600 sn arasinda olmali.")

# --- kayit klasoru ---
# Ses kayitlari kisisel veridir ve depoya GIRMEZ: depo klasorunun DISINDA,
# bir ust klasordeki Kayitlar/ altina yazilir. Varsayilan alt klasor: yeni (depo/../Kayitlar/yeni).
# Ucuncu arguman verilirse o alt klasore (yoksa olusturulur), ornek: egitim -> Kayitlar/egitim, test/ek_konusma.
# Roller (klasor adi = rol): test (egitime ASLA) · dogrulama (egitime girmez) · egitim · tani_deneme (hicbir yere).
# Script hangi klasorden calistirilirsa calistirilsin yer degismez.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # python\ -> ortak yollar.py
import yollar as Y
KAYITLAR = str(Y.KAYITLAR)
alt = sys.argv[3] if len(sys.argv) > 3 else "yeni"
parcalar = alt.replace("\\", "/").split("/")
if len(parcalar) > 2 or not all(p.replace("_", "").isalnum() for p in parcalar):
    raise SystemExit("Klasor: harf, rakam ve _ ; en fazla bir alt seviye. Ornek: egitim, dogrulama, test/ek_konusma")
alt = os.path.join(*parcalar)
KLASOR = os.path.join(KAYITLAR, alt)
os.makedirs(KLASOR, exist_ok=True)

# --- dosya adi ---
# Etiketli kullanim:  python kaydet.py g02_alkis   -> kayit_g02_alkis.wav
# Etiketsiz kullanim: python kaydet.py             -> kayit_1.wav, kayit_2.wav ...
# Sureli kullanim:    python kaydet.py sarj_takili 30  -> 30 sn kayit (varsayilan 5 sn)
# Klasorlu kullanim:  python kaydet.py B1_egitim_yakin 900 egitim -> Kayitlar/egitim/kayit_B1_egitim_yakin.wav
# Secenekler (sira onemsiz):  --cal <liste.wav> (laptoptan cal)  ·  --bekle <sn> (Enter'dan sonra bekle, sonra basla)
etiket = sys.argv[1] if len(sys.argv) > 1 else ""
if len(sys.argv) > 2:
    try:
        SANIYE = float(sys.argv[2])
    except ValueError:
        raise SystemExit("Sure sayi olmali, ornek: python kaydet.py sarj_takili 30")
    if not 0 < SANIYE <= 1200:
        raise SystemExit("Sure 0-1200 sn arasinda olmali (20 dk).")
if CAL and CAL_SN > SANIYE - 2:
    raise SystemExit(f"Liste {CAL_SN:.0f} sn, kayit {SANIYE:g} sn: kayit en az {int(CAL_SN) + 5} sn olmali.")
if etiket:
    dosya = os.path.join(KLASOR, f"kayit_{etiket}.wav")
    if os.path.exists(dosya):
        raise SystemExit(f"{dosya} zaten var, baska bir etiket ver (eskisinin uzerine yazilmasin).")
else:
    i = 1
    while os.path.exists(os.path.join(KLASOR, f"kayit_{i}.wav")):
        i += 1
    dosya = os.path.join(KLASOR, f"kayit_{i}.wav")

if BEKLE:
    print(f"{BEKLE:g} sn sonra kayit baslayacak -> {os.path.basename(dosya)}. Uzaklasabilirsin.")
    kalan = BEKLE
    while kalan > 0:
        time.sleep(min(10, kalan)); kalan -= 10
        if kalan > 0: print(f"  {kalan:g} sn")

ser = serial.Serial(PORT, BAUD, timeout=1)
# Alma tamponu 1 MB (~30 sn ses). 2 Aralik 2026: 12,6 dk'lik bir kayitta 1 paket (512 ornek = 32 ms) kayboldu.
# Olasi sebep (dogrulanmadi): Windows suruculunun varsayilan tamponu kucuk; laptop bir an yavaslarsa (or. sessiz
# mod) tasar. Buyuk tamponla sonraki kayitlarda kayip gorulmedi.
if hasattr(ser, "set_buffer_size"):
    ser.set_buffer_size(rx_size=1 << 20)
ser.reset_input_buffer()
print(f"KAYIT BASLADI: {SANIYE:g} sn -> {dosya}")
if CAL:
    print(f"Liste LAPTOPTAN calinacak ({CAL_SN:.0f} sn): {os.path.basename(CAL)}")
    print("Kontrol: Rahatsiz Etmeyin acik, sistem sesleri kapali, laptop sesi sabit (%50). Laptopa dokunma.")
else:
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
            elif CAL:
                # ilk gecerli paket: kart akiyor -> listeyi baslat (arka planda, kayit dongusunu bekletmez)
                winsound.PlaySound(CAL, winsound.SND_FILENAME | winsound.SND_ASYNC)
            ilk = False
            ses += buf[k + 2:k + 2 + PAKET]
            del buf[:k + 2 + PAKET]
        else:
            del buf[:k + 1]       # sahte isaret, bir byte ilerle

ser.close()
if CAL:
    winsound.PlaySound(None, 0)   # liste hala caliyorsa durdur
ses = ses[:hedef]

with wave.open(dosya, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(bytes(ses))

print(f"Bitti -> {dosya} olustu ({len(ses) / 2 / RATE:.1f} sn)")
if atlanan:
    print(f"UYARI: akis ortasinda {atlanan} byte kayboldu (veri kaybi var).")
