# First and second jump of a double jump, on one method for the reference captures and our renders:
# loudest 10 ms RMS (dBFS) in [t, t + 0.35 s], energy (dB) over that window, both against the median 10 ms RMS of the
# 0.6 s before the first jump (the background).
#   python jumpcheck.py <wav> <t_first> <t_second> [<wav> <t1> <t2> ...]
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from au import load, SR

W = int(0.01 * SR)


def env(x):
    n = len(x) // W
    return np.sqrt(np.mean(x[:n * W].reshape(n, W) ** 2, axis=1))


def db(v):
    return 20 * np.log10(max(v, 1e-12))


args = sys.argv[1:]
for i in range(0, len(args), 3):
    wav, t1, t2 = args[i], float(args[i + 1]), float(args[i + 2])
    x = load(wav)
    e = env(x)
    k = lambda t: int(t / 0.01)
    bg = np.median(e[k(t1 - 0.6):k(t1 - 0.02)])
    out = []
    for t in (t1, t2):
        seg = e[k(t - 0.02):k(t + 0.35)]
        pk = db(seg.max())
        en = 10 * np.log10(np.mean(seg ** 2) + 1e-24)
        out.append((pk, en))
    print(f'{os.path.basename(wav):22s} bg {db(bg):6.1f}  1st pk {out[0][0] - db(bg):+5.1f} en {out[0][1] - db(bg):+5.1f}   '
          f'2nd pk {out[1][0] - db(bg):+5.1f} en {out[1][1] - db(bg):+5.1f}   2nd-1st pk {out[1][0] - out[0][0]:+4.1f} en {out[1][1] - out[0][1]:+4.1f}')
