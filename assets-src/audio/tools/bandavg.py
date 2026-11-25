# Average level per band over a stretch: python bandavg.py <wav> <from> <to>   (see behaviour.py for the bands)
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from au import load, SR
from behaviour import stft, bands, BNAMES
x = load(sys.argv[1])
a, b = float(sys.argv[2]), float(sys.argv[3])
seg = x[int(a * SR):int(b * SR)]
t, f, S = stft(seg, n=2048, hop=480)
P = S.mean(axis=0)
norm = 10 * np.log10(2048 * 2048 / 4)
row = [10 * np.log10(P.sum() + 1e-20) - norm]
for lo, hi in [(20, 150), (150, 600), (600, 2500), (2500, 8000), (8000, 20000)]:
    k = (f >= lo) & (f < hi)
    row.append(10 * np.log10(P[k].sum() + 1e-20) - norm)
cen = (P * f).sum() / P.sum()
print(f'{os.path.basename(sys.argv[1]):28s} {a:5.2f}-{b:5.2f}  all {row[0]:6.1f}  ' + '  '.join(f'{n} {v:6.1f}' for n, v in zip(BNAMES, row[1:])) + f'  centroid {cen:5.0f}')
