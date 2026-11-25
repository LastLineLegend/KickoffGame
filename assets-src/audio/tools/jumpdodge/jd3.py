# Round 3: jump and dodge built to the fine measurements (jd3m.py): 27 third-octave band curves, the tone pair's pitch,
# fall and level over the noise, and the onset balance. Textures are ours (burner roar, compressed-air hiss, a broom swing,
# synthesised thump, nail-gun crack, tones); the reference is only measured.
import numpy as np, json
from scipy.signal import sosfilt, butter, resample_poly
from cand import load, src, write, SR
import jd3m as M
P = M.P
REF = json.load(open(P + 'jd3_ref.json'))
SPURT = '2017/Fascinated Sound - Scene Shop Tool Box/Compressed Air 06 Hiss and Spurt.wav'
NAIL = '2017/Fascinated Sound - Scene Shop Tool Box/Impact Nail Gun 01 Single Shot Compressed Air and Action.wav'
BURN = '2017/Digital Rain Lab - Driving Forces/Gas Burner Stereo 4.wav'
BROOM = '2019/Soundholder - Swipes And Whooshes/swipes and whooshes broom long stick slow and long swings stereo ORTF 8040.wav'
t_ = lambda n: np.arange(n) / SR
def norm(y): return y / (np.max(np.abs(y)) + 1e-9)
def sos(kind, f, order=2): return butter(order, f, kind, fs=SR, output='sos')
def rec(path, start, n, hp=None, lp=None):
    x = src(path)[int(start * SR):int(start * SR) + n]
    if len(x) < n: x = np.concatenate([x, np.zeros(n - len(x))])
    if hp: x = sosfilt(sos('hp', hp), x)
    if lp: x = sosfilt(sos('lp', lp), x)
    return norm(x)
def drift(n, rate, depth, seed):
    r = np.random.default_rng(seed).standard_normal(int(n / SR * rate) + 3)
    return 1 + depth * np.interp(np.arange(n) / SR * rate, np.arange(len(r)), r)

# ---- shaping to 27 band curves, with an onset gain and a body gain per band ----
NF, HOP = 2048, 256
FR = np.fft.rfftfreq(NF, 1 / SR); LOGF = np.log(np.maximum(FR, 20))
CENT = np.array(REF['jump']['cent']); LC = np.log(CENT)
EDG = [(c / 2 ** (1 / 6), c * 2 ** (1 / 6)) for c in CENT]
# a band too narrow for this window's bins borrows its neighbours'
MASK = []
for a, b in EDG:
    m = (FR >= a) & (FR < b)
    if m.sum() == 0: m = (FR >= a / 1.6) & (FR < b * 1.6)
    MASK.append(m)
def stft(x):
    w = np.hanning(NF); n = (len(x) - NF) // HOP + 1
    return np.array([np.fft.rfft(x[i * HOP:i * HOP + NF] * w) for i in range(n)])
def istft(X, n):
    w = np.hanning(NF); y = np.zeros(n + NF); z = np.zeros(n + NF)
    for i, F in enumerate(X):
        y[i * HOP:i * HOP + NF] += np.fft.irfft(F) * w; z[i * HOP:i * HOP + NF] += w * w
    return (y / np.maximum(z, 1e-3))[:n]
def smooth_cols(A, k):
    ker = np.hanning(2 * k + 1); ker /= ker.sum(); pad = np.pad(A, ((k, k), (0, 0)), mode='edge')
    return np.stack([np.convolve(pad[:, b], ker, mode='valid') for b in range(A.shape[1])], axis=1)
def shape(tex, curves, n, g_on, g_body):
    x = np.concatenate([np.zeros(NF // 2), tex[:n], np.zeros(NF)])
    X = stft(x); m = len(X)
    tt = (np.arange(m) * HOP) / SR                      # frame centre relative to the sound's start
    Pw = np.abs(X) ** 2
    own = np.stack([Pw[:, k].mean(axis=1) for k in MASK], axis=1)
    fast, slow = smooth_cols(own, 3), smooth_cols(own, 12)       # ~15 ms and ~65 ms
    mix = np.clip((tt - 0.08) / 0.1, 0, 1)[:, None]
    own = fast ** (1 - mix) * slow ** mix                        # sharp at the onset, gentle in the body
    want_db = np.stack([M.model(curves[b], tt) for b in range(len(CENT))], axis=1)
    gsel = (1 - mix) * np.array(g_on)[None, :] + mix * np.array(g_body)[None, :]
    gb = 10 ** ((want_db + gsel) / 20) / np.sqrt(own + 1e-10 * own.max())
    G = np.array([np.interp(LOGF, LC, np.log(gb[i] + 1e-12)) for i in range(m)])
    return istft(X * np.exp(G), len(x))[NF // 2:NF // 2 + n]

def measure(y, nf):
    o = M.onset_frame(y); b = M.bands(y)[o:o + nf]
    if len(b) < nf: b = np.vstack([b, np.full((nf - len(b), len(CENT)), -120.0)])
    return b
def fit_gains(build, avg, rounds=5):
    nb = len(CENT); g_on, g_body = np.zeros(nb), np.zeros(nb)
    nf = len(avg); t = np.arange(nf) * M.HOP / SR
    on, bo = t < 0.1, (t >= 0.15) & (t < 0.9)
    floor = avg.max() - 60
    for _ in range(rounds):
        o = measure(build(g_on, g_body), nf)
        for b in range(nb):
            for sel, g in ((on, g_on), (bo, g_body)):
                w = sel & (avg[:, b] > floor)
                if w.sum(): g[b] += 0.8 * np.median(np.clip(avg[w, b] - o[w, b], -15, 15))
    return g_on, g_body

# ---- the tone pair ----
def tone_pair(n, f0, fall, t0, t1, ratio0, ratio1, main_env, part_env, seed):
    t = t_(n); k = np.clip((t - t0) / (t1 - t0), 0, 1)
    f = f0 * (1 - fall * k)
    r = ratio0 + (ratio1 - ratio0) * k
    out = []
    for j, (fr, env) in enumerate(((f, main_env), (f * r, part_env))):
        y = np.zeros(n)
        for d, det in enumerate((-0.003, 0.0, 0.004)):
            ff = fr * (1 + det) * drift(n, 4, 0.004, seed * 31 + j * 7 + d)
            y += np.sin(2 * np.pi * np.cumsum(ff) / SR + 1.7 * d + j) * drift(n, 6, 0.12, seed * 17 + j * 5 + d)
        out.append(y / 3 * env)
    return out
def env_from(points, n):
    tt, vv = zip(*points); return np.interp(t_(n), tt, vv)

def thump(n, f_hi, f_lo, tau_f, tau, h2=0.35):
    t = t_(n); f = f_lo + (f_hi - f_lo) * np.exp(-t / tau_f)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + h2 * np.sin(2 * ph)) * np.exp(-t / tau) * np.clip(t / 0.003, 0, 1)
def crack(n, seed, at, hp):
    c = rec(NAIL, .07 + 0.003 * seed, int(0.05 * SR), hp=hp) * np.exp(-t_(int(0.05 * SR)) / 0.008)
    y = np.zeros(n); i = int(at * SR); y[i:i + len(c)] = c; return y

# measured: the jump's main tone over the noise peaks ~16 dB at 0.25-0.35 s; the partner ~0.6-0.67x, strongest ~0.5 s
JUMP_MAIN = [(0, 0), (0.08, 0.25), (0.15, 0.55), (0.25, 1.0), (0.38, 0.95), (0.45, 0.45), (0.55, 0.35), (0.65, 0.15), (0.8, 0.08), (1.0, 0)]
JUMP_PART = [(0, 0), (0.1, 0.2), (0.2, 0.35), (0.3, 0.55), (0.45, 0.75), (0.55, 0.75), (0.7, 0.5), (0.85, 0.3), (1.1, 0)]
DODGE_MAIN = [(0, 0.2), (0.1, 0.4), (0.2, 0.9), (0.3, 1.0), (0.4, 0.55), (0.6, 0.4), (0.8, 0.3), (1.0, 0.1), (1.2, 0)]
DODGE_PART = [(0, 0.15), (0.2, 0.35), (0.35, 0.7), (0.5, 0.8), (0.7, 0.6), (0.9, 0.35), (1.2, 0)]

CORR = {}
def corr(key, n):
    c = CORR.get(key)
    if c is None: return np.ones(n)
    return 10 ** (np.interp(t_(n), np.arange(len(c)) * 0.05, c) / 20)
def jump_layers(n, take, f0):
    rng = np.random.default_rng(take); t = t_(n)
    noise = 1.0 * rec(BURN, 11.0 + 0.9 * take, n, hp=35) + 0.55 * rec(SPURT, 1.35 + rng.uniform(0, .3), n, hp=1500)
    main, part = tone_pair(n, f0, 0.09, 0.12, 0.6, 0.67, 0.62, env_from(JUMP_MAIN, n) * corr(('jump', take, 0), n), env_from(JUMP_PART, n) * corr(('jump', take, 1), n), take)
    th = thump(n, 125 + rng.uniform(-5, 5), 95 + rng.uniform(-4, 4), 0.06, 0.05) + 0.6 * norm(sosfilt(sos('bandpass', [65, 95], 2), rng.standard_normal(n))) * np.exp(-t / 0.03)
    snap = crack(n, take, 0.0, 600) + 0.8 * crack(n, take + 3, 0.04, 2500) + 0.4 * crack(n, take + 4, 0.152 + 0.004 * (take % 3), 2500)   # clicks where the reference's are
    return noise, main, part, th + 0.6 * snap
def dodge_layers(n, take, f0):
    rng = np.random.default_rng(take + 9); t = t_(n)
    noise = (0.9 * rec(BURN, 15.0 + 0.9 * take, n, hp=35) + 0.8 * rec(BROOM, 1.0 + 0.04 * take, n, hp=40) * np.exp(-np.maximum(0, t - 0.45) / 0.18)
             + 0.5 * rec(SPURT, 0.02 + rng.uniform(0, .2), n, hp=2000))
    main, part = tone_pair(n, f0, 0.06, 0.1, 0.8, 0.62, 0.58, env_from(DODGE_MAIN, n) * corr(('dodge', take, 0), n), env_from(DODGE_PART, n) * corr(('dodge', take, 1), n), take + 40)
    th = thump(n, 72 + rng.uniform(-4, 4), 50 + rng.uniform(-3, 3), 0.08, 0.1, 0.3)
    snap = crack(n, take + 3, 0.0, 2500) * 0.7 + 2.4 * crack(n, take + 5, 0.08 if take == 3 else 0.15, 2500)
    return noise, main, part, th + 0.6 * snap

def build(kind, take, f0, tone_db=(0.0, 0.0)):
    r = REF[kind]; curves = r['curves']; avg = np.array(r['avg'])
    dur = 1.3 if kind == 'jump' else 1.9; n = int(dur * SR)
    noise, main, part, hit = (jump_layers if kind == 'jump' else dodge_layers)(n, take, f0)
    # tones and the hit go in before shaping, so the band curves govern the whole; their levels against the noise are set
    # by tone_db (fitted below, from the measured prominence)
    tex = noise + 10 ** (tone_db[0] / 20) * 0.25 * main + 10 ** (tone_db[1] / 20) * 0.2 * part + 0.9 * hit
    b = lambda g1, g2: shape(tex, curves, n, g1, g2)
    g1, g2 = fit_gains(b, avg)
    y = lowfix(b(g1, g2), avg)
    na, nb_ = int(0.002 * SR), int(0.25 * SR)
    y[:na] *= np.linspace(0, 1, na); y[-nb_:] *= np.linspace(1, 0, nb_) ** 2
    y = np.tanh(norm(y) * 0.95 * 1.4) / np.tanh(1.4)
    return y, avg

LNF, LHOP = 8192, 512
LFR = np.fft.rfftfreq(LNF, 1 / SR)
def lowfix(y, avg, rounds=2):
    """a second, sub-only pass with a long window (it tells 50, 63 and 80 Hz apart): per band up to 160 Hz, the gap to
    the reference smoothed over ~0.1 s, applied after the onset"""
    nb = int(np.sum(CENT <= 160)); nf = len(avg); tA = np.arange(nf) * M.HOP / SR
    for _ in range(rounds):
        o = measure(y, nf); fl = avg.max() - 60
        err = np.clip(np.maximum(avg[:, :nb], fl) - np.maximum(o[:, :nb], fl), -10, 10)
        k = 10; ker = np.hanning(2 * k + 1); ker /= ker.sum()
        err = np.stack([np.convolve(np.pad(err[:, b], k, mode='edge'), ker, mode='valid') for b in range(nb)], axis=1)
        err *= np.clip((tA - 0.08) / 0.07, 0, 1)[:, None]
        oo = M.onset_frame(y) * M.HOP
        x = np.concatenate([np.zeros(LNF // 2), y, np.zeros(LNF)]); w = np.hanning(LNF)
        nfr = (len(x) - LNF) // LHOP + 1; out = np.zeros(len(x)); z = np.zeros(len(x))
        lcl = np.log(CENT[:nb]); lf = np.log(np.maximum(LFR, 20))
        roll = np.clip((250 - LFR) / 90, 0, 1)                   # full below 160 Hz, none above 250
        for i in range(nfr):
            tc = (i * LHOP - oo) / SR
            e = np.array([np.interp(tc, tA, err[:, b]) for b in range(nb)])
            g = 10 ** (np.interp(lf, lcl, e) * roll / 20)
            F = np.fft.rfft(x[i * LHOP:i * LHOP + LNF] * w) * g
            out[i * LHOP:i * LHOP + LNF] += np.fft.irfft(F) * w; z[i * LHOP:i * LHOP + LNF] += w * w
        y = (out / np.maximum(z, 1e-3))[LNF // 2:LNF // 2 + len(y)]
    return y
def prom_curve(y, lo, hi):
    f, pr = M.track(y, lo, hi)
    pa = M.partner(y, f)
    return f, pr, pa
# measured prominence (dB over the noise), averaged over the takes that show the tone
TARGET = {
  'jump': ([(0.1, 8), (0.15, 11), (0.2, 14), (0.25, 16.5), (0.3, 15.5), (0.35, 16), (0.4, 14), (0.45, 9), (0.5, 9), (0.55, 8), (0.6, 6), (0.7, 5), (0.9, 4)],
           [(0.1, 7), (0.15, 9), (0.2, 9), (0.25, 12), (0.3, 12), (0.35, 14), (0.4, 13), (0.45, 13), (0.5, 15), (0.55, 14), (0.6, 12), (0.7, 11), (0.75, 11), (0.8, 9), (0.9, 8)]),
  'dodge': ([(0.0, 8), (0.1, 8), (0.15, 11), (0.2, 10), (0.25, 13), (0.3, 13), (0.35, 9), (0.4, 9), (0.45, 8), (0.5, 6), (0.6, 8), (0.7, 7), (0.9, 6)],
            [(0.0, 7), (0.1, 7), (0.2, 9), (0.25, 10), (0.3, 11), (0.35, 9), (0.4, 9), (0.45, 10), (0.5, 11), (0.6, 10), (0.7, 9), (0.8, 7), (0.9, 6)]),
}
def prom_at(times, f, pr, pa):
    tt = np.arange(len(f)) * M.THOP / SR
    def at(vals, t):
        m = (np.abs(tt - t) < 0.03) & ~np.isnan(vals)
        return np.nanmean(vals[m]) if m.any() else 0.0   # not found: under the threshold
    return [at(pr, t) for t in times], [at(pa[:, 1], t) for t in times]
def calibrate(kind, take, f0, rounds=3):
    grid = np.arange(0, 1.0, 0.05)
    tm = np.interp(grid, *zip(*TARGET[kind][0])); tp = np.interp(grid, *zip(*TARGET[kind][1]))
    for _ in range(rounds):
        y, avg = build(kind, take, f0)
        f, pr, pa = prom_curve(y, f0 * 0.8, f0 * 1.2)
        om, op = prom_at(grid, f, pr, pa)
        for j, (tgt, got) in enumerate(((tm, om), (tp, op))):
            c = CORR.get((kind, take, j), np.zeros(len(grid)))
            err = np.clip(np.array(tgt) - np.array(got), -8, 8)
            err = np.convolve(np.pad(err, 1, mode='edge'), [0.25, 0.5, 0.25], mode='valid')
            CORR[(kind, take, j)] = np.clip(c + 0.7 * err, -20, 12)
    return build(kind, take, f0)
if __name__ == '__main__':
    import sys, pickle
    for kind, f0s, lo_hi in (('jump', (470, 620, 740), None), ('dodge', (440, 600, 720), None)):
        for take, f0 in enumerate(f0s, 1):
            y, avg = calibrate(kind, take, f0)
            write(P + f'jd3_{kind}{take}.wav', norm(y) * 10 ** (-1 / 20))
            o = measure(y, len(avg)); fl = avg.max() - 60
            gap = np.mean(np.abs(np.maximum(o, fl) - np.maximum(avg, fl)), axis=0)
            f, pr, pa = prom_curve(y, f0 * 0.8, f0 * 1.2)
            ks = range(0, int(0.9 * SR / M.THOP), 5)
            print(f'{kind}{take} f0 {f0}: band gap mean {gap.mean():.1f} dB (worst {CENT[np.argmax(gap)]:.0f} Hz {gap.max():.1f})')
            print('   tone ' + ' '.join(f'{k*M.THOP/SR:.2f}:{f[k]:.0f}/{pr[k]:.0f}' if not np.isnan(f[k]) else '-' for k in ks))
            print('   part ' + ' '.join(f'{pa[k,0]:.2f}/{pa[k,1]:.0f}' if not np.isnan(pa[k, 0]) else '-' for k in ks))
    pickle.dump(CORR, open(P + 'jd3_corr.pkl', 'wb'))
