# The reference's tone map: every narrow peak (>9 dB over the noise, 180-2200 Hz) every 25 ms, grouped into lines by
# frequency continuity; each take's lines expressed as ratios to its first strong line, to compare takes.
import numpy as np, json
import jd3m as M
from cand import load, SR
R = M.R
def peaks(x, hop=0.025):
    S = M.spec(x, 8192, int(hop * SR)); fr = np.fft.rfftfreq(8192, 1 / SR); out = []
    for k, Pk in enumerate(S):
        m = np.where((fr > 180) & (fr < 2200))[0]
        out.append([(fr[i], M.prominence(Pk, i)) for i in m[1:-1] if Pk[i] >= Pk[i - 1] and Pk[i] >= Pk[i + 1] and M.prominence(Pk, i) > 9])
    return out
def group(pk, hop=0.025, tol=0.025, gap=3):
    lines = []   # each: list of (t, f, prom)
    for k, row in enumerate(pk):
        for f, p in row:
            best = None
            for L in lines:
                tl, fl, _ = L[-1]
                if k * hop - tl <= gap * hop + 1e-9 and abs(f / fl - 1) < tol:
                    if best is None or abs(f / fl - 1) < abs(f / best[-1][1] - 1): best = L
            if best is not None and best[-1][0] != k * hop: best.append((k * hop, f, p))
            elif best is None: lines.append([(k * hop, f, p)])
    return [L for L in lines if len(L) >= 4]
res = {}
for f in ['jump_0.ogg', 'jump_1.ogg', 'jump_2.ogg', 'jump_3.ogg', 'flip_1.ogg', 'flip_3.ogg']:
    x = load(R + f); o = M.onset_frame(x) * M.HOP; x = x[o:]
    L = group(peaks(x))
    L = sorted(L, key=lambda L: L[0][0])
    # base: the strongest line starting before 0.3 s above 400 Hz
    cands = [l for l in L if l[0][0] < 0.3 and np.mean([q[1] for q in l]) > 400]
    base = max(cands, key=lambda l: max(q[2] for q in l))[0][1] if cands else 1.0
    print(f'\n{f}  base {base:.0f} Hz')
    rows = []
    for l in L:
        t0, t1 = l[0][0], l[-1][0]; f0, f1 = l[0][1], l[-1][1]; pm = max(q[2] for q in l); pa = np.mean([q[2] for q in l])
        rows.append((t0, t1, f0 / base, f1 / base, pm, pa))
        print(f'  {t0:4.2f}-{t1:4.2f}s  {f0:6.0f} -> {f1:6.0f} Hz  ratio {f0/base:5.3f} -> {f1/base:5.3f}  prom max {pm:4.1f} mean {pa:4.1f}')
    res[f] = {'base': base, 'lines': rows}
json.dump(res, open(M.P + 'jd3_lines.json', 'w'))
