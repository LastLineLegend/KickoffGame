# Boost, round 2: each measured band its own layer of our roar (and synthesis), with its own level and its own fade,
# levels fitted to the reference's measured band levels (coarse: six broad bands). Prints the gaps, writes the files.
import sys, json
from boostbuild import *
from boostcmp import groups, cmp, loopcmp, R, NAMES
EDGES = [(20, 120), (120, 350), (350, 1100), (1100, 3600), (3600, 9000), (9000, 18000)]
def split(r):
    out = []
    for lo_, hi_ in EDGES:
        if lo_ <= 20: out.append(lp(r, hi_, 4))
        elif hi_ >= 18000: out.append(hp(r, lo_, 4))
        else: out.append(bp(r, lo_, hi_, 3))
    return out

def ignition2(g, n=int(1.55 * SR)):
    t = t_(n)
    r = roar_src(n / SR, 'jet', 45.0)
    parts = split(r)
    sub_noise = lp(rng.standard_normal(n), 100, 4) * churn(n, 12, 0.8, 3)
    parts[0] = norm(parts[0]) + norm(sub_noise)
    # fades, as measured: the top first, the lows last
    t0 = [0.42, 0.42, 0.3, 0.26, 0.24, 0.22]
    tau = [0.26, 0.25, 0.24, 0.2, 0.17, 0.09]
    swell = np.clip((t - 0.05) / 0.07, 0, 1)
    y = np.zeros(n)
    for b, part in enumerate(parts):
        env = np.exp(-np.maximum(0, t - t0[b]) / tau[b]) * swell
        y += norm(part) * env * 10 ** (g[b] / 20)
    # the pitched thump and the ignition burst on top
    f = 85 + 40 * np.exp(-t / 0.05)
    ph = 2 * np.pi * np.cumsum(f) / SR
    th = (np.sin(ph) + 0.35 * np.sin(2 * ph)) * np.exp(-t / 0.1)
    th[:int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    y += th * 10 ** (g[6] / 20)
    a = int(0.06 * SR)
    ig = norm(hp(src(ROCKET)[int(0.02 * SR):int(0.02 * SR) + int(0.4 * SR)], 300)) * np.exp(-t_(int(0.4 * SR)) / 0.1)
    y[a:a + len(ig)] += ig * 10 ** (g[7] / 20)
    fo = int(0.12 * SR); y[-fo:] *= np.linspace(1, 0, fo)
    return sat(norm(y) * 0.9, 1.8)

def loop2(g, dur=3.0):
    n = int(dur * SR)
    r = roar_src(dur, 'jet', 47.0)
    parts = split(r)
    parts[0] = norm(parts[0]) + norm(lp(rng.standard_normal(n), 100, 4) * churn(n, 13, 0.8, 9))
    parts[1] = parts[1] * churn(n, 11, 0.5, 5)
    y = sum(norm(p) * 10 ** (g[b] / 20) for b, p in enumerate(parts))
    return sat(norm(y) * 0.9, 1.8)

def fit(build, ref, window, g0, rounds=4):
    """adjust each band's level until its average over `window` (s) matches the reference's"""
    g = list(g0)
    rg = groups(ref)
    a, b = int(window[0] / 0.02), int(window[1] / 0.02)
    for _ in range(rounds):
        o = groups(build(g))
        # compare each band relative to the low band (the loudest-frame normalisation moves as levels change)
        od = o[a:b].mean(axis=0); rd = rg[a:b].mean(axis=0)
        for k in range(6): g[k] += np.clip((rd[k] - rd[1]) - (od[k] - od[1]), -8, 8) * 0.8
    return g

if __name__ == '__main__':
    gi = fit(ignition2, load(R + 'boostStart_0.ogg'), (0.1, 0.5), [0, 0, -6, -8, -10, -16, 0, -6])
    gl = fit(loop2, load(R + 'boostLoop_0.ogg'), (0.05, 1.6), [0, 0, -10, -12, -14, -20])
    ig, lo_ = ignition2(gi), loop2(gl)
    write(P + 'bf_ign.wav', ig); write(P + 'bf_loop.wav', lo_)
    print('ignition gains', [round(v, 1) for v in gi]); print('loop gains', [round(v, 1) for v in gl])
    cmp('ignition', ig, load(R + 'boostStart_0.ogg'))
    loopcmp(lo_, load(R + 'boostLoop_0.ogg'))
    json.dump({'ign': gi, 'loop': gl}, open(P + 'bf_gains.json', 'w'))
