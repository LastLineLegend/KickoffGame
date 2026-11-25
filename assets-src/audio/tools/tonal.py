# Finds loud, strongly periodic stretches (buzzers, horns, whistles) inside long ambiences.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au, numpy as np
p = sys.argv[1]; lo = float(sys.argv[2]) if len(sys.argv) > 2 else 60; hi = float(sys.argv[3]) if len(sys.argv) > 3 else 1200
x = au.load(p); sr = au.SR; w = sr // 4
rows = []
for i in range(0, len(x) - w, w):
    s = x[i:i + w]
    # periodicity at full rate on a short window
    seg = s - s.mean(); F = np.fft.rfft(seg, 2 * len(seg)); ac = np.fft.irfft(np.abs(F) ** 2)[:len(seg)]
    if ac[0] <= 0: continue
    ac /= ac[0]; a, b = int(sr / hi), int(sr / lo); k = a + int(np.argmax(ac[a:b]))
    rows.append((i / sr, au.rms_db(s), sr / k, ac[k]))
med = np.median([r[1] for r in rows])
print('median level %.1f' % med)
run = []
for r in rows + [(1e9, -200, 0, 0)]:
    if r[3] > 0.6 and r[1] > med + 4:
        run.append(r)
    else:
        if len(run) >= 2:
            print('%7.2f-%7.2f  rms %.1f  f0 %.0f  conf %.2f' % (run[0][0], run[-1][0] + 0.25, np.mean([q[1] for q in run]), np.median([q[2] for q in run]), np.mean([q[3] for q in run])))
        run = []
