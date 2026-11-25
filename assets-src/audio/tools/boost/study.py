# Study a sound: third-octave band energy every 20 ms, tonal peaks and their pitch over time, transients.
import sys, numpy as np
sys.path.insert(0, 'assets-src/audio/tools')
from cand import load, SR
CENT = [40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000]
def bands_over_time(x, hop=0.02):
    n = int(0.04 * SR); h = int(hop * SR); win = np.hanning(n)
    fr = np.fft.rfftfreq(n, 1 / SR)
    edges = [(c / 2 ** (1 / 6), c * 2 ** (1 / 6)) for c in CENT]
    out = []
    for i in range(0, len(x) - n, h):
        X = np.abs(np.fft.rfft(x[i:i + n] * win)) ** 2
        out.append([10 * np.log10(X[(fr >= a) & (fr < b)].sum() + 1e-12) for a, b in edges])
    return np.array(out)
def tonal(x, t0, t1):
    seg = x[int(t0 * SR):int(t1 * SR)]
    n = len(seg); X = np.abs(np.fft.rfft(seg * np.hanning(n))); fr = np.fft.rfftfreq(n, 1 / SR)
    m = (fr > 60) & (fr < 8000)
    Xm = X[m]; fm = fr[m]
    # peaks clearly above their neighbourhood (tonal lines, not noise)
    med = np.array([np.median(Xm[max(0, i - 40):i + 40]) for i in range(len(Xm))])
    ratio = Xm / (med + 1e-12)
    idx = [i for i in range(1, len(Xm) - 1) if ratio[i] > 6 and Xm[i] >= Xm[i - 1] and Xm[i] >= Xm[i + 1]]
    idx = sorted(idx, key=lambda i: -Xm[i])[:6]
    return sorted((int(fm[i]), round(20 * np.log10(ratio[i]), 1)) for i in idx)
if __name__ != '__main__': sys.argv = sys.argv[:1]
for f in sys.argv[1:]:
    x = load(f); B = bands_over_time(x); top = B.max()
    print(f'\n=== {f.split("/")[-1]}  {len(x)/SR:.2f}s')
    # a compact view: groups of bands (sub 40-100, low 125-315, lowmid 400-1k, mid 1.25-3.15k, high 4-8k, air 10-16k), every 60 ms
    groups = [(0, 5), (5, 10), (10, 15), (15, 20), (20, 24), (24, 27)]
    print('   t   ' + '  '.join(f'{n:>6s}' for n in ['sub', 'low', 'lowmid', 'mid', 'high', 'air']))
    for i in range(0, len(B), 3):
        row = [10 * np.log10(np.sum(10 ** (B[i, a:b] / 10))) - top for a, b in groups]
        print(f'{i*0.02:5.2f} ' + '  '.join(f'{v:6.1f}' for v in row))
    for (t0, t1) in [(0, 0.15), (0.15, 0.5), (0.5, 1.0), (1.0, min(1.6, len(x) / SR))]:
        if t1 > t0 + 0.05: print(f'tonal lines {t0:.2f}-{t1:.2f}s: {tonal(x, t0, t1)}')
