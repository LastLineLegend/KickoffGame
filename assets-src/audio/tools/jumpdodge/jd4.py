# Round 4: the tones as the reference's measured line map (jd3lines.py): each line a gliding oscillator at its measured
# frequency ratio, times and level over the noise, on the round-3 noise and hit, shaped to the 27 band curves.
# Two tone patterns, each at two pitches, as the reference's takes are (jump: A = jump_0/2, B = jump_1/3; dodge: A's
# pattern as in flip_3, and flip_1's late tones). Only numbers come from the reference.
import numpy as np, json, pickle
from cand import load, write, SR
import jd3m as M
import jd3 as B3
P = M.P
LINES = json.load(open(P + 'jd3_lines.json'))
t_ = B3.t_

def template(take_file, min_prom=12.0, t_max=1.0):
    d = LINES[take_file]
    return [l for l in d['lines'] if l[4] >= min_prom and l[0] < t_max]
def line_tone(n, base, line, seed):
    t0, t1, r0, r1, pm, pa = line
    t = t_(n); k = np.clip((t - t0) / max(t1 - t0, 1e-3), 0, 1)
    f = base * (r0 + (r1 - r0) * k) * B3.drift(n, 4, 0.002, seed)
    env = np.clip((t - (t0 - 0.035)) / 0.05, 0, 1) * np.clip(((t1 + 0.045) - t) / 0.06, 0, 1)
    env = env * env * (3 - 2 * env) * (0.55 + 0.45 * np.sin(np.pi * k))   # swells and fades, as the reference's lines do
    y = np.zeros(n)
    for d, det in enumerate((-0.0015, 0.0015)):
        y += np.sin(2 * np.pi * np.cumsum(f * (1 + det)) / SR + seed + 2.1 * d)
    return y / 2 * env * np.clip(B3.drift(n, 3, 0.22, seed + 99), 0.3, 2)

def prom_lines(y, base, lines):
    S = M.spec(y, 8192, 1200); fr = np.fft.rfftfreq(8192, 1 / SR); hop = 1200 / SR
    o = M.onset_frame(y) * M.HOP // 1200
    out = []
    for (t0, t1, r0, r1, pm, pa) in lines:
        best = 0.0; vals = []
        for k in range(int(t0 / hop) + o, int(t1 / hop) + o + 1):
            if k >= len(S): break
            tc = (k - o) * hop; r = r0 + (r1 - r0) * np.clip((tc - t0) / max(t1 - t0, 1e-3), 0, 1)
            m = np.where((fr > base * r * 0.98) & (fr < base * r * 1.02))[0]
            if len(m) == 0: continue
            i = m[np.argmax(S[k][m])]
            p = M.prominence(S[k], i); best = max(best, p); vals.append(max(p, 0))
        out.append((best, np.mean(vals) if vals else 0.0))
    return np.array(out)

def build(kind, take, base, lines, gains=None):
    r = B3.REF[kind]; curves = r['curves']; avg = np.array(r['avg'])
    dur = 1.3 if kind == 'jump' else 1.9; n = int(dur * SR)
    if kind == 'jump': noise, _, _, hit = B3.jump_layers(n, take, base)
    else: noise, _, _, hit = B3.dodge_layers(n, take, base)
    if gains is None: gains = np.array([10 ** ((l[4] - 14) / 20) for l in lines])
    tones = sum(g * line_tone(n, base, l, 7 * take + j) for j, (l, g) in enumerate(zip(lines, gains))) if lines else 0
    tex = noise + 0.22 * tones + 0.9 * hit
    b = lambda g1, g2: B3.shape(tex, curves, n, g1, g2)
    g1, g2 = B3.fit_gains(b, avg)
    y = B3.lowfix(b(g1, g2), avg)
    na, nb_ = int(0.002 * SR), int(0.25 * SR)
    y[:na] *= np.linspace(0, 1, na); y[-nb_:] *= np.linspace(1, 0, nb_) ** 2
    return np.tanh(B3.norm(y) * 0.95 * 1.4) / np.tanh(1.4), avg, gains

def calibrate(kind, take, base, lines, rounds=4):
    gains = None
    for _ in range(rounds):
        y, avg, gains = build(kind, take, base, lines, gains)
        got = prom_lines(y, base, lines)
        # aim at the measured average over the line's span, and half-way to its peak
        err = 0.6 * (np.array([l[5] for l in lines]) - got[:, 1]) + 0.4 * (np.array([l[4] for l in lines]) - got[:, 0])
        gains = gains * 10 ** (np.clip(err, -10, 10) * 0.8 / 20)
    y, avg, gains = build(kind, take, base, lines, gains)
    return y, avg, gains, prom_lines(y, base, lines)

# takes: (kind, take no., tone pattern from, its base in the reference, our base)
TAKES = [('jump', 1, 'jump_2.ogg', 727, 727), ('jump', 2, 'jump_0.ogg', 814, 814),
         ('jump', 3, 'jump_1.ogg', 480, 480), ('jump', 4, 'jump_3.ogg', 434, 434),
         ('dodge', 1, 'flip_3.ogg', 662, 662), ('dodge', 2, 'flip_3.ogg', 662, 600), ('dodge', 3, 'flip_1.ogg', 1939, 1939)]
if __name__ == '__main__':
    for kind, take, src_file, ref_base, base in TAKES:
        lines = template(src_file, t_max=1.0 if kind == 'jump' else 1.6)
        y, avg, gains, got = calibrate(kind, take, base, lines)
        write(P + f'jd4_{kind}{take}.wav', B3.norm(y) * 10 ** (-1 / 20))
        o = B3.measure(y, len(avg)); fl = avg.max() - 60
        gap = np.mean(np.abs(np.maximum(o, fl) - np.maximum(avg, fl)), axis=0)
        wm = np.array([l[4] for l in lines]); wa = np.array([l[5] for l in lines])
        print(f'{kind}{take} ({src_file} pattern, base {base}): {len(lines)} lines; over the noise, peak off {np.mean(np.abs(wm - got[:, 0])):.1f} dB, '
              f'average off {np.mean(np.abs(wa - got[:, 1])):.1f} dB; band gap {gap.mean():.1f} dB')
