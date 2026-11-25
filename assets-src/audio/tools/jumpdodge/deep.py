# Deeper study of a sound's texture, to compare the reference's jump/dodge with ours:
#  - roughness: how much each band's envelope wobbles at 15-120 Hz (a growl) against slow change (<12 Hz)
#  - flatness: noise (1) against tone (0) per band over time
#  - centroid and the frequency below which 85% of the energy lies, every 25 ms (a falling 'running out' sweep shows here)
#  - tonal lines: the strongest narrow peaks every 50 ms, and whether they are harmonics of one pitch
import sys, numpy as np
from scipy.signal import hilbert, butter, sosfiltfilt
from cand import load, SR
EDGES = [(30, 112), (112, 355), (355, 1120), (1120, 3550), (3550, 9000), (9000, 18000)]
NAMES = ['sub', 'low', 'lowmid', 'mid', 'high', 'air']
def band(x, lo, hi):
    return sosfiltfilt(butter(4, [lo, hi], 'bandpass', fs=SR, output='sos'), x)
def roughness(x, t0, t1):
    out = []
    for lo, hi in EDGES:
        e = np.abs(hilbert(band(x, lo, hi)))[int(t0 * SR):int(t1 * SR)]
        e = e / (e.mean() + 1e-12)
        # remove the slow trend, keep the wobble
        n = len(e); E = np.abs(np.fft.rfft((e - e.mean()) * np.hanning(n))) ** 2; f = np.fft.rfftfreq(n, 1 / SR)
        slow = E[(f > 1) & (f < 12)].sum(); fast = E[(f >= 15) & (f < 120)].sum()
        peak = f[(f >= 15) & (f < 120)][np.argmax(E[(f >= 15) & (f < 120)])]
        out.append((10 * np.log10(fast / (slow + 1e-12)), int(peak), float(np.std(e))))
    return out
def frames(x, hop=0.025, n=2048):
    w = np.hanning(n); fr = np.fft.rfftfreq(n, 1 / SR); rows = []
    for i in range(0, len(x) - n, int(hop * SR)):
        P = np.abs(np.fft.rfft(x[i:i + n] * w)) ** 2
        tot = P.sum() + 1e-20
        c = (fr * P).sum() / tot; r = fr[np.searchsorted(np.cumsum(P) / tot, 0.85)]
        flat = []
        for lo, hi in EDGES:
            m = (fr >= lo) & (fr < hi); p = P[m] + 1e-20
            flat.append(np.exp(np.mean(np.log(p))) / np.mean(p))
        rows.append((i / SR, c, r, flat, P))
    return rows, fr
def lines(P, fr, k=5):
    m = (fr > 150) & (fr < 3000); Pm = P[m]; fm = fr[m]
    med = np.array([np.median(Pm[max(0, i - 25):i + 25]) for i in range(len(Pm))])
    r = Pm / (med + 1e-20)
    idx = [i for i in range(1, len(Pm) - 1) if r[i] > 8 and Pm[i] >= Pm[i - 1] and Pm[i] >= Pm[i + 1]]
    idx = sorted(idx, key=lambda i: -Pm[i])[:k]
    return sorted((int(fm[i]), int(10 * np.log10(r[i]))) for i in idx)
for f in sys.argv[1:]:
    x = load(f); x = x / (np.abs(x).max() + 1e-12)
    print(f'\n=== {f.split("/")[-1]}')
    for (t0, t1) in [(0.15, 0.45), (0.45, 0.8)]:
        r = roughness(x, t0, t1)
        print(f' roughness {t0}-{t1}s (fast/slow dB, wobble peak Hz, env std): ' + '  '.join(f'{n} {a:+.0f}/{p}/{s:.2f}' for n, (a, p, s) in zip(NAMES, r)))
    rows, fr = frames(x)
    print('   t   centroid  85%    flatness sub low lowmid mid high air        lines (Hz, dB over the noise)')
    for i, (t, c, r, flat, P) in enumerate(rows):
        if i % 2 or t > 1.0: continue
        print(f' {t:4.2f} {c:7.0f} {r:6.0f}    ' + ' '.join(f'{v:4.2f}' for v in flat) + '   ' + str(lines(P, fr)))
