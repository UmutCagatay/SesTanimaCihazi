import os
import wave

import serial

PORT = "COM5"  # kendi portun
BAUD = 460800  # ESP koduyla AYNI olmali
SANIYE = 5  # kac saniye kaydedecek
RATE = 16000

# --- bos siradaki dosya adini bul ---
i = 1
while os.path.exists(f"kayit_{i}.wav"):
    i += 1
dosya = f"kayit_{i}.wav"

ser = serial.Serial(PORT, BAUD, timeout=2)
ser.reset_input_buffer()
print(f"{SANIYE} saniye kayit basliyor -> {dosya} - KONUS/ALKISLA...")

hedef = RATE * 2 * SANIYE  # 16-bit = ornek basina 2 byte
data = bytearray()
while len(data) < hedef:
    data += ser.read(hedef - len(data))

ser.close()

with wave.open(dosya, "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(bytes(data))

print(f"Bitti -> {dosya} olustu")
