"""Zemin (sessiz ortam) kaydi kontrolu.

Kullanim: python zemin.py <kayit.wav> [<kayit2.wav> ...] [--atla SN]

Her kayit icin:
  - 100-1000 Hz bandinin seviyesi (dBFS, RMS; tam olcek 32768)
  - butun bandin seviyesi (dBFS, 30 Hz ustu; DC ve oda ugultusu disarida)
  - 66,5 / 133 / 199,5 / 266 Hz tonlarinin cevresine gore ustunlugu (dB):
    tepe (ton +-1 Hz icindeki en yuksek PSD) - cevre ortancasi (ton +-3..15 Hz).
    Temiz zeminde ~0 dB; eski USB kablosunun ugultusunda +10...+23 dB (Gunluk 08).
  - saniye saniye 100-1000 Hz seviyesi (motor acik/kapali bolumlerini ayirt etmek icin)
Ilk --atla saniye (varsayilan 1) atlanir.
"""
import sys

import numpy as np
import soundfile as sf

TONLAR = [66.5, 133.0, 199.5, 266.0]


def bant_db(x, fs, alt, ust):
    """[alt, ust] Hz bandinin RMS seviyesi (dBFS). FFT'de bant disi sifirlanir (yalniz numpy)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / fs)
    X[(f < alt) | (f > ust)] = 0
    y = np.fft.irfft(X, len(x))
    return 20 * np.log10(np.sqrt(np.mean(y ** 2)) / 32768 + 1e-12)


def yuksek_db(x, fs, alt=30):
    return bant_db(x, fs, alt, fs / 2)


def welch(x, fs, n):
    """Ortalama guc spektrumu: Hann penceresi, n ornek, %50 bindirme."""
    w = np.hanning(n)
    parcalar = [x[i:i + n] * w for i in range(0, len(x) - n + 1, n // 2)]
    p = np.mean([np.abs(np.fft.rfft(c)) ** 2 for c in parcalar], axis=0)
    return np.fft.rfftfreq(n, 1 / fs), p


def ton_ustunlugu(x, fs):
    f, p = welch(x, fs, fs * 2)  # 0,5 Hz cozunurluk
    pdb = 10 * np.log10(p + 1e-20)
    sonuc = []
    for t in TONLAR:
        tepe = pdb[np.abs(f - t) <= 1.0].max()
        cevre = pdb[(np.abs(f - t) >= 3) & (np.abs(f - t) <= 15)]
        sonuc.append(tepe - np.median(cevre))
    return sonuc


def main():
    arg = sys.argv[1:]
    atla = 1.0
    if "--atla" in arg:
        i = arg.index("--atla")
        atla = float(arg[i + 1])
        del arg[i:i + 2]
    if not arg:
        raise SystemExit(__doc__)
    for yol in arg:
        x, fs = sf.read(yol, dtype="float64")
        if x.ndim > 1:
            x = x[:, 0]
        x = x * 32768 if np.abs(x).max() <= 1.0 else x
        x = x[int(atla * fs):]
        print(f"=== {yol}  ({len(x) / fs:.1f} sn, ilk {atla:g} sn atlandi)")
        print(f"  100-1000 Hz: {bant_db(x, fs, 100, 1000):6.1f} dBFS   30 Hz ustu: {yuksek_db(x, fs):6.1f} dBFS")
        u = ton_ustunlugu(x, fs)
        print("  ton ustunlugu (dB): " + "  ".join(f"{t:g} Hz {v:+.1f}" for t, v in zip(TONLAR, u)))
        sn = []
        for k in range(int(len(x) // fs)):
            parca = x[k * fs:(k + 1) * fs]
            sn.append(bant_db(parca, fs, 100, 1000) if len(parca) > 100 else float("nan"))
        print("  saniye saniye 100-1000 Hz (dBFS): " + " ".join(f"{v:.0f}" for v in sn))


if __name__ == "__main__":
    main()
