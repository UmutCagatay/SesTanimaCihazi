# Kayit kontrol betigi: WAV dosyalarinin temiz olup olmadigini sayilarla gosterir.
# Kullanim:  python analiz.py dosya1.wav [dosya2.wav ...]
# Ek kutuphane gerekmez (sadece Python standart kutuphanesi).
#
# Olculenler:
#   r      : komsu ornek benzerligi. Gercek seste ~0.9-1, byte kaymis kayitta ~0.
#   kirpma : |x| >= 32767 olan ornek sayisi (0 olmali; yakin alkis vb. istisna).
#   DC     : 100 ms'lik dilimlerin ortalamasi (~0 olmali; acilis kaymasi varsa buyur).
#   seviye : tepe / RMS ve en sessiz / en yuksek 100 ms dilimi, dBFS cinsinden.
import array
import glob
import math
import sys
import wave


def dbfs(v):
    return 20 * math.log10(max(v, 1) / 32767)


def analiz(yol):
    with wave.open(yol, "rb") as w:
        fs, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        if sw != 2:
            print(f"  16-bit degil (byte/ornek={sw}), atlandi")
            return
        x = array.array("h", w.readframes(n))
    print(f"  fs={fs} Hz  kanal={ch}  ornek={n}  sure={n / fs:.2f} sn")

    m = sum(x) / len(x)
    num = sum((x[i] - m) * (x[i + 1] - m) for i in range(len(x) - 1))
    den = sum((v - m) ** 2 for v in x)
    print(f"  r = {num / den:.3f}   (temiz ~0.9-1, kaymis ~0)")

    kirpik = [i for i, v in enumerate(x) if v >= 32767 or v <= -32768]
    print(f"  kirpilan ornek = {len(kirpik)}", end="")
    if kirpik:
        anlar = sorted({round(i / fs, 2) for i in kirpik})
        print(f"   anlar (sn): {anlar[:10]}{' ...' if len(anlar) > 10 else ''}", end="")
    print()

    pk = max(abs(v) for v in x)
    rms = math.sqrt(den / len(x))
    print(f"  tepe = {pk} ({dbfs(pk):.1f} dBFS)   RMS = {rms:.0f} ({dbfs(rms):.1f} dBFS)")

    d = fs // 10
    dilimler = [x[i:i + d] for i in range(0, len(x) - d + 1, d)]
    ort = [sum(s) / d for s in dilimler]
    print(f"  DC: genel = {m:.1f}   ilk 5 dilim = {[round(v) for v in ort[:5]]}   "
          f"min/max = {min(ort):.0f} / {max(ort):.0f}")
    sev = [dbfs(math.sqrt(sum((v - m) ** 2 for v in s) / d)) for s in dilimler]
    print(f"  100 ms seviye: en sessiz = {min(sev):.1f} dBFS   en yuksek = {max(sev):.1f} dBFS")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Kullanim: python analiz.py dosya1.wav [dosya2.wav ...]")
    # Windows komut satiri *.wav'i kendisi acmaz; joker karakteri burada aciyoruz.
    yollar = []
    for arg in sys.argv[1:]:
        yollar += sorted(glob.glob(arg)) or [arg]
    for yol in yollar:
        print(f"=== {yol}")
        analiz(yol)
