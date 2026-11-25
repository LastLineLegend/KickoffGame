# Finds steady stretches (level and pitch both holding) in long engine/jet/crowd takes.
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au

def steady(path, minlen=3.0, tol_db=1.2, tol_f=0.05, lo=20, hi=400):
    x = au.load(path)
    sr = au.SR
    w, h = sr, sr // 2
    rows = []
    for i in range(0, len(x) - w + 1, h):
        s = x[i:i + w]
        f, c = au.f0(s, lo=lo, hi=hi)
        rows.append((i / sr, au.rms_db(s), f, c, float(au.db(au.frames_rms(s) + 1e-10).std())))
    segs, a = [], 0
    for k in range(1, len(rows) + 1):
        brk = k == len(rows)
        if not brk:
            ref = rows[a]
            brk = abs(rows[k][1] - np.mean([r[1] for r in rows[a:k]])) > tol_db or abs(rows[k][2] / max(np.median([r[2] for r in rows[a:k]]), 1e-6) - 1) > tol_f or rows[k][4] > 2.0
        if brk:
            t0, t1 = rows[a][0], rows[k - 1][0] + 1.0
            if t1 - t0 >= minlen:
                seg = x[int(t0 * sr):int(t1 * sr)]
                segs.append((t0, t1, np.mean([r[1] for r in rows[a:k]]), np.median([r[2] for r in rows[a:k]]), np.mean([r[3] for r in rows[a:k]]), au.spectrum_stats(seg)))
            a = k
    return len(x) / sr, segs

if __name__ == '__main__':
    for p in sys.argv[1:]:
        if p.startswith('--'): continue
        dur, segs = steady(p)
        print('%s  dur %.1fs' % (os.path.basename(p)[:110], dur))
        for t0, t1, r, f, c, st in segs:
            print('   %7.1f-%7.1f (%5.1fs) rms %6.1f f0 %6.1f (%.2f) cen %5.0f bands %s' % (t0, t1, t1 - t0, r, f, c, st['centroid'], ' '.join('%2.0f' % (100 * b) for b in st['bands'])))
