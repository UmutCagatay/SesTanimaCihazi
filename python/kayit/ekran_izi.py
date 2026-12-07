"""Kayitta OLED ekranin ve titresim motorunun izi var mi? (Gunluk 15, 7 Aralik 2026)

Kullanim: python ekran_izi.py <kayit.wav> [<kayit2.wav> ...]

Neden: 6 Aralik kayit gununde A4/A5 icin zemin_testi ekrani acti; kayit_akisi
geri yuklendiginde yalniz ESP32 yeniden basladi, OLED'in kendi denetleyicisi
elektrigi kesilmedigi icin acik kaldi -> sonraki "temiz" kayitlarin cogunda
ekran cizirtisi vardi. USB cikarilip takilinca ekran kapanir.
Her kayit oturumundan once 30 sn zemin kaydi alinir ve bu betikten gecer;
"EKRAN IZI VAR" ise kayda baslanmaz.

Olculenler (yalniz numpy + standart kutuphane; Windows .venv'de ve
device_bash'te calisir):
  - OLED tonlari: 83,8 / 167,6 / 251,4 Hz ve 5360 Hz (Gunluk 10 B1).
    4 sn'lik Hann pencereli parcalarin ortalama guc spektrumunda tonun
    +-1,5 Hz tepesi / +-15 Hz ortancasi (dB). Temiz: ~0...+10, ekran acik: +17...+35.
  - Motor ritmi (zemin_testi: 5 sn acik / 5 sn kapali): 30-100 Hz bant
    enerjisinin 0,5 sn'lik dilimlerde otokorelasyonu; 10 sn gecikmede ~+1 ve
    5 sn gecikmede ~-1 ise motor calisiyor.
Karar: en az 2 ton >= 15 dB -> EKRAN IZI VAR; 5360 Hz ya da iki ton >= 10 dB ->
SINIRDA (tekrar al / bak); motor ritmi -> MOTOR IZI VAR. 5360 Hz ayirt edici:
fan, kapi vurusu ve eski USB kablosu yalniz alcak tonlari yukseltiyor.
Ilk 1 sn atlanir.
"""
import sys
import wave

import numpy as np

FS = 16000
OLED_TONLARI = [83.8, 167.6, 251.4, 5360.0]
ESIK_VAR = 15.0
ESIK_SINIR = 10.0


def yukle(yol):
    with wave.open(yol) as f:
        if f.getframerate() != FS or f.getnchannels() != 1 or f.getsampwidth() != 2:
            raise SystemExit(f"{yol}: 16 kHz mono 16 bit bekleniyordu")
        x = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16)
    return x.astype(np.float64)[FS:] / 32768


def ton_ustunlugu(x, f0):
    n = 4 * FS
    parcalar = [x[i:i + n] for i in range(0, len(x) - n + 1, n)]
    if not parcalar:
        raise SystemExit("kayit en az 5 sn olmali")
    S = np.mean([np.abs(np.fft.rfft(p * np.hanning(n))) ** 2 for p in parcalar], axis=0)
    f = np.fft.rfftfreq(n, 1 / FS)
    tepe = S[(f > f0 - 1.5) & (f < f0 + 1.5)].max()
    cevre = np.median(S[(f > f0 - 15) & (f < f0 + 15)])
    return 10 * np.log10(tepe / cevre)


def motor_ritmi(x):
    n = FS // 2
    d = x[:len(x) // n * n].reshape(-1, n)
    if len(d) < 30:
        return float("nan"), float("nan")
    F = np.fft.rfft(d * np.hanning(n), axis=1)
    f = np.fft.rfftfreq(n, 1 / FS)
    e = 10 * np.log10((np.abs(F[:, (f >= 30) & (f <= 100)]) ** 2).sum(1) + 1e-12)
    e = e - e.mean()
    ac = lambda L: float(np.corrcoef(e[:-L], e[L:])[0, 1])
    return ac(20), ac(10)


def main():
    yollar = sys.argv[1:]
    if not yollar:
        print(__doc__)
        sys.exit(1)
    kotu = 0
    for yol in yollar:
        x = yukle(yol)
        t = [ton_ustunlugu(x, f0) for f0 in OLED_TONLARI]
        a10, a5 = motor_ritmi(x)
        var = sum(v >= ESIK_VAR for v in t) >= 2
        # 5360 Hz OLED'e ozgu (fan, kapi vurusu, eski kablo bu tonu vermiyor)
        sinir = not var and (t[3] >= ESIK_SINIR or sum(v >= ESIK_SINIR for v in t) >= 2)
        motor = a10 >= 0.6 and a5 <= -0.4
        karar = []
        if var:
            karar.append("EKRAN IZI VAR")
        elif sinir:
            karar.append("SINIRDA")
        if motor:
            karar.append("MOTOR IZI VAR")
        sonuc = " + ".join(karar) if karar else "TEMIZ"
        if var or motor:
            kotu += 1
        tonlar = " ".join(f"{f0:g}:{v:+.1f}" for f0, v in zip(OLED_TONLARI, t))
        print(f"{sonuc:14s} | {tonlar} dB | motor 10sn {a10:+.2f} 5sn {a5:+.2f} | {yol}")
    sys.exit(1 if kotu else 0)


if __name__ == "__main__":
    main()
